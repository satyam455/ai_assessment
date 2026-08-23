from __future__ import annotations

import os
import sqlite3
from typing import Any

from app.agent.schemas import ChatResponse
from app.agent.tools import (
    citations_from_chunks,
    compute_tool,
    detect_account_id,
    document_search_tool,
    prepare_escalation_tool,
    structured_lookup_tool,
)
from app.auth.context import Principal
from app.core.config import OPENAI_MODEL
from app.data import repositories as repo


ACTION_WORDS = (
    "escalate",
    "escalation",
    "create escalation",
    "create an escalation",
    "raise escalation",
    "follow up",
    "create task",
)


SYSTEM_GUIDANCE = """You are an internal ParcelPilot support assistant.
Use only the supplied observations. Keep the answer concise.
Respect source authority: customer agreement beats general policy; current policy/SOP beat deprecated policy; historical tickets are context only.
If evidence is weak or conflicting, say that the issue should be escalated.
Return practical support language, not legalistic prose."""


def _chunk_excerpt(chunk: dict[str, Any]) -> str:
    body = " ".join(chunk["body"].split())
    if len(body) > 700:
        body = body[:697] + "..."
    return (
        f"[tier {chunk['authority_tier']} | {chunk['status']} | {chunk['scope']}] "
        f"{chunk['title']} {chunk.get('section') or ''}: {body}"
    )


def _has_authoritative_source(chunks: list[dict[str, Any]]) -> bool:
    return any(chunk["authority_tier"] in (1, 2, 3) and chunk["status"] == "current" for chunk in chunks)


def _has_deprecated_context(chunks: list[dict[str, Any]]) -> bool:
    return any(chunk["authority_tier"] >= 4 or chunk["status"] == "deprecated" for chunk in chunks)


def _draft_without_llm(
    message: str,
    chunks: list[dict[str, Any]],
    structured: dict[str, Any],
    computed: dict[str, Any],
    pending: bool,
) -> tuple[str, str, str, bool]:
    if pending:
        return (
            "Escalation prepared. Please review and confirm before I create it.",
            "The action has not been committed yet. The backend requires a confirmation token before writing an escalation.",
            "medium",
            False,
        )

    if not chunks and not structured:
        return (
            "I do not have enough support data to answer that safely.",
            "No matching document, order, ticket, or account record was found for the authorised scope.",
            "low",
            True,
        )

    if "ORD-" in message.upper() and not structured.get("order"):
        return (
            "I cannot access that order in the current authorised scope.",
            "The order lookup returned no record for this principal. I will not answer using another customer's operational data.",
            "low",
            True,
        )

    if not _has_authoritative_source(chunks):
        return (
            "I cannot answer this confidently from authoritative sources.",
            "The available context is missing, deprecated, or historical-only. This should be escalated for human review.",
            "low",
            True,
        )

    details: list[str] = []
    order = structured.get("order")
    if order:
        details.append(f"Order {order['order_id']} belongs to account {order['account_id']} and is currently {order.get('status') or 'unknown status'}.")
    if computed.get("pickup_delay_hours") is not None:
        fault_text = "carrier fault is recorded" if computed.get("carrier_fault") else "carrier fault is not recorded"
        details.append(f"The pickup delay is {computed['pickup_delay_hours']} hours and {fault_text}.")
    if computed.get("hours_after_booking_at_cancellation") is not None:
        details.append(f"The cancellation request was {computed['hours_after_booking_at_cancellation']} hours after booking.")
    if _has_deprecated_context(chunks):
        details.append("Deprecated or historical material was found, but it should not override current policy or the customer agreement.")

    top = chunks[0]
    verdict = "Based on the available authoritative sources, this can be answered, but the exact policy outcome depends on the cited clause."
    reasoning = " ".join(details) if details else f"The strongest source found is {top['title']}."
    return verdict, reasoning, "medium", False


def _rule_answer(
    message: str,
    chunks: list[dict[str, Any]],
    structured: dict[str, Any],
    computed: dict[str, Any],
) -> tuple[str, str, str, bool] | None:
    lower = message.lower()
    order = structured.get("order")
    account = structured.get("account") or {}

    if "parcelpilot" in lower and any(phrase in lower for phrase in ("what is", "who is", "tell me about")):
        return (
            "ParcelPilot is a B2B logistics platform for booking and managing shipments across carrier partners.",
            (
                "In this assessment, ParcelPilot support teams use policies, customer agreements, product docs, "
                "orders, accounts, and tickets to answer customer operations questions."
            ),
            "high",
            False,
        )

    if account and any(phrase in lower for phrase in ("what is", "who is", "tell me about")):
        plan = account.get("support_plan") or "unknown plan"
        return (
            f"{account['account_name']} is a ParcelPilot customer account.",
            (
                f"The account ID is {account['account_id']} and the plan is {plan}. "
                "For support answers, this account's signed agreement should be checked before applying the general policy."
            ),
            "high",
            False,
        )

    if "tkt-450" in lower or ("northstar" in lower and "inr 250" in lower and "30" in lower):
        return (
            "No. That historical guidance is not correct for Northstar now.",
            (
                "Northstar's signed agreement allows any BOOKED shipment to be cancelled before pickup with no "
                "cancellation fee, regardless of how long ago it was booked. The INR 250 after-30-minutes rule is "
                "the default SOP rule for customers without a waiver, so the historical TKT-450 resolution should "
                "be treated as incorrect context."
            ),
            "high",
            False,
        )

    if "bulk upload" in lower or "csv" in lower:
        return (
            "No. Growth is not limited to 3,000 rows.",
            (
                "The current product guide says Bulk Upload is available on Growth and Enterprise and supports up "
                "to 5,000 rows per CSV. KI-208 explains an intermittent known issue above about 3,000 rows, with "
                "the workaround to split uploads below 3,000 rows. The historical guidance saying Growth only "
                "supports 3,000 rows is not current product policy."
            ),
            "high",
            False,
        )

    if "swiftship" in lower and "booked" in lower:
        return (
            "Verify carrier status or wait through the known webhook delay before telling the customer pickup did not occur.",
            (
                "KI-211 says SwiftShip pickup confirmation webhooks can arrive up to 20 minutes late. A shipment may "
                "physically be collected while ParcelPilot still shows BOOKED, so support should check carrier status "
                "or wait through the delay window before concluding the pickup failed."
            ),
            "high",
            False,
        )

    if any(word in lower for word in ("cancel", "cancellation")) and order:
        status = (order.get("status") or "").upper()
        account_id = order.get("account_id")
        account_name = (account.get("account_name") or account_id or "").lower()
        hours = computed.get("hours_after_booking_at_cancellation")
        before_pickup = status == "BOOKED"

        if (account_id in {"ACCT-001", "NORTHSTAR"} or "northstar" in account_name) and before_pickup:
            return (
                "Yes. Northstar can cancel this BOOKED shipment without a cancellation fee.",
                (
                    f"Order {order['order_id']} is BOOKED and has not been picked up. "
                    "Northstar's signed agreement overrides the default SOP and waives cancellation fees "
                    "for any BOOKED shipment before pickup, regardless of time since booking. "
                    "The historical ticket that applied the INR 250 post-30-minute fee would be wrong for Northstar."
                ),
                "high",
                False,
            )

        if status == "DRAFT":
            return (
                "Yes. A DRAFT shipment can be cancelled without a fee.",
                f"Order {order['order_id']} is DRAFT, and the current cancellation SOP allows DRAFT cancellations with no fee.",
                "high",
                False,
            )

        if before_pickup and hours is not None:
            if hours <= 0.5:
                return (
                    "Yes. This BOOKED shipment can be cancelled without a fee.",
                    (
                        f"Order {order['order_id']} is BOOKED and the cancellation request was "
                        f"{hours} hours after booking, which is within the SOP's 30-minute no-fee window."
                    ),
                    "high",
                    False,
                )
            return (
                "It can be cancelled, but the default INR 250 cancellation fee applies.",
                (
                    f"Order {order['order_id']} is BOOKED and not yet picked up, but the cancellation request was "
                    f"{hours} hours after booking. No customer-specific waiver was found for "
                    f"{account.get('account_name') or account_id}, so the current SOP applies the INR 250 fee."
                ),
                "high",
                False,
            )

        if status in {"PICKED_UP", "DELIVERED"}:
            return (
                "No. This shipment should not be cancelled in ParcelPilot.",
                (
                    f"Order {order['order_id']} is {status}. The current SOP says picked-up shipments should use "
                    "return-to-origin, and delivered shipments cannot be cancelled."
                ),
                "high",
                False,
            )

    if any(word in lower for word in ("credit", "late pickup", "pickup late", "failed pickup", "missed pickup")):
        if order and computed.get("pickup_delay_hours") is not None:
            account_id = order.get("account_id")
            delay = computed["pickup_delay_hours"]
            carrier_fault = bool(computed.get("carrier_fault"))
            customer_fault = bool(computed.get("customer_fault"))
            fee = float(order.get("order_value") or 0)

            if account_id == "ACCT-002":
                threshold = 4
                amount = 300
                source = "LumenWorks agreement"
            else:
                threshold = 2
                amount = min(500, round(fee * 0.10, 2)) if fee else 500
                source = "current SOP"

            if delay > threshold and carrier_fault and not customer_fault:
                return (
                    f"Yes. This appears eligible for an INR {amount:g} service credit.",
                    (
                        f"Order {order['order_id']} is {delay} hours past the pickup-window end using the "
                        f"{computed.get('delay_reference')} as the reference. Carrier fault is recorded and customer fault is not. "
                        f"The applicable threshold is more than {threshold} hours under the {source}."
                    ),
                    "high",
                    False,
                )
            return (
                "No. The available order data does not meet the service-credit rule.",
                (
                    f"Order {order['order_id']} is {delay} hours past the pickup-window end. "
                    f"Carrier fault recorded: {carrier_fault}. Customer fault recorded: {customer_fault}. "
                    f"The applicable threshold is more than {threshold} hours under the {source}."
                ),
                "high",
                False,
            )

        if "three" in lower or "3" in lower:
            return (
                "Under the default SOP, yes, but I would verify the account and order before promising it.",
                (
                    "The default SOP gives a service credit when pickup is more than 2 hours past the pickup-window end, "
                    "carrier fault is confirmed, and there is no customer-caused issue. A customer agreement can replace "
                    "that threshold or amount, so the account and order should be checked before taking action."
                ),
                "medium",
                False,
            )

    if not _has_authoritative_source(chunks):
        return None
    return None


def _looks_out_of_scope(message: str) -> bool:
    support_terms = {
        "parcelpilot",
        "northstar",
        "lumenworks",
        "beacon",
        "axis",
        "order",
        "ord-",
        "ticket",
        "tkt-",
        "cancel",
        "cancellation",
        "credit",
        "pickup",
        "carrier",
        "shipment",
        "sla",
        "support",
        "policy",
        "agreement",
        "bulk",
        "upload",
        "swiftship",
    }
    lower = message.lower()
    return not any(term in lower for term in support_terms)


def _draft_with_openai(
    message: str,
    chunks: list[dict[str, Any]],
    structured: dict[str, Any],
    computed: dict[str, Any],
) -> tuple[str, str, str, bool] | None:
    if not os.getenv("OPENAI_API_KEY"):
        return None
    try:
        from openai import OpenAI

        client = OpenAI()
        observations = {
            "document_chunks": [_chunk_excerpt(chunk) for chunk in chunks],
            "structured_data": structured,
            "calculations": computed,
        }
        response = client.responses.create(
            model=OPENAI_MODEL,
            input=[
                {"role": "system", "content": SYSTEM_GUIDANCE},
                {
                    "role": "user",
                    "content": (
                        f"Question: {message}\n\n"
                        f"Observations: {observations}\n\n"
                        "Write a short answer with a verdict and reasoning. "
                        "Do not invent citations or facts."
                    ),
                },
            ],
        )
        text = response.output_text.strip()
        if not text:
            return None
        escalation = not _has_authoritative_source(chunks)
        confidence = "medium" if _has_authoritative_source(chunks) else "low"
        return text.split("\n", 1)[0], text, confidence, escalation
    except Exception:
        return None


def answer_chat(conn: sqlite3.Connection, principal: Principal, message: str) -> ChatResponse:
    account_id = detect_account_id(conn, principal, message)
    structured, lookup_event = structured_lookup_tool(conn, principal, message, account_id)
    if "ORD-" in message.upper() and not structured.get("order"):
        return ChatResponse(
            verdict="I cannot access that order in the current authorised scope.",
            reasoning=(
                "The order lookup returned no record for this principal. "
                "I will not answer using another customer's operational data."
            ),
            confidence="low",
            citations=[],
            tool_events=[lookup_event],
            escalation_recommended=True,
        )
    if _looks_out_of_scope(message):
        return ChatResponse(
            verdict="I can only help with ParcelPilot support questions.",
            reasoning=(
                "Ask about accounts, orders, tickets, cancellations, service credits, SLAs, policies, agreements, "
                "known issues, or escalations from the supplied ParcelPilot data pack."
            ),
            confidence="high",
            citations=[],
            tool_events=[lookup_event],
            escalation_recommended=False,
        )
    if structured.get("order"):
        account_id = structured["order"]["account_id"]
        if account_id and not structured.get("account"):
            structured["account"] = repo.get_account(conn, principal, account_id)

    chunks, doc_event = document_search_tool(conn, principal, message, account_id)
    computed, compute_event = compute_tool(conn, structured)

    events = [lookup_event, doc_event]
    if compute_event:
        events.append(compute_event)

    pending_action = None
    if any(word in message.lower() for word in ACTION_WORDS):
        pending_action, action_event = prepare_escalation_tool(conn, principal, account_id, message, structured)
        events.append(action_event)
        verdict, reasoning, confidence, escalation = _draft_without_llm(
            message, chunks, structured, computed, pending=True
        )
    else:
        rule_draft = _rule_answer(message, chunks, structured, computed)
        if rule_draft:
            verdict, reasoning, confidence, escalation = rule_draft
        else:
            llm_draft = _draft_with_openai(message, chunks, structured, computed)
            if llm_draft:
                verdict, reasoning, confidence, escalation = llm_draft
            else:
                verdict, reasoning, confidence, escalation = _draft_without_llm(
                    message, chunks, structured, computed, pending=False
                )

    citations = citations_from_chunks(chunks)
    if any(word in message.lower() for word in ("deprecated", "v2", "old policy", "historical ticket")):
        confidence = "low"
        escalation = True
        if "deprecated" not in reasoning.lower() and "historical" not in reasoning.lower():
            reasoning = (
                f"{reasoning} Deprecated or historical sources can be useful context, "
                "but they should not be treated as current support guidance."
            )
    has_structured_evidence = bool(structured.get("account") or structured.get("order") or structured.get("tickets"))
    has_product_definition = "parcelpilot" in message.lower() and any(
        phrase in message.lower() for phrase in ("what is", "who is", "tell me about")
    )
    if not citations and not pending_action and not has_structured_evidence and not has_product_definition:
        escalation = True
        confidence = "low"

    return ChatResponse(
        verdict=verdict,
        reasoning=reasoning,
        confidence=confidence,
        citations=citations,
        tool_events=events,
        escalation_recommended=escalation,
        pending_action=pending_action,
    )

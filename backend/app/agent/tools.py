from __future__ import annotations

import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

from app.agent.schemas import Citation, PendingAction, ToolEvent
from app.auth.context import Principal
from app.data import repositories as repo


ORDER_RE = re.compile(r"\bORD-[A-Za-z0-9-]+\b", re.IGNORECASE)
TICKET_RE = re.compile(r"\bT(?:KT)?-[A-Za-z0-9-]+\b", re.IGNORECASE)


def extract_order_id(message: str) -> str | None:
    match = ORDER_RE.search(message)
    return match.group(0).upper() if match else None


def extract_ticket_id(message: str) -> str | None:
    match = TICKET_RE.search(message)
    return match.group(0).upper() if match else None


def detect_account_id(conn: sqlite3.Connection, principal: Principal, message: str) -> str | None:
    if principal.role == "customer":
        return principal.account_id
    lower_message = message.lower()
    for account in repo.list_accessible_accounts(conn, principal):
        account_name = (account.get("account_name") or "").lower()
        if account["account_id"].lower() in lower_message or (
            account_name and any(part and part in lower_message for part in account_name.split())
        ):
            return account["account_id"]
    for token in re.findall(r"[A-Za-z][A-Za-z0-9_-]{2,}", message):
        account = repo.find_account_by_name(conn, principal, token)
        if account:
            return account["account_id"]
    return None


def document_search_tool(
    conn: sqlite3.Connection, principal: Principal, query: str, account_id: str | None
) -> tuple[list[dict[str, Any]], ToolEvent]:
    chunks = repo.search_documents(conn, principal, query, account_id=account_id)
    return chunks, ToolEvent(
        tool="document_search",
        summary=f"Found {len(chunks)} relevant document chunks",
        data={
            "query": query,
            "account_id": account_id,
            "results": [
                {
                    "title": chunk["title"],
                    "section": chunk["section"],
                    "authority_tier": chunk["authority_tier"],
                    "status": chunk["status"],
                    "scope": chunk["scope"],
                }
                for chunk in chunks
            ],
        },
    )


def structured_lookup_tool(
    conn: sqlite3.Connection, principal: Principal, message: str, account_id: str | None
) -> tuple[dict[str, Any], ToolEvent]:
    data: dict[str, Any] = {}
    order_id = extract_order_id(message)
    ticket_id = extract_ticket_id(message)
    if order_id:
        data["order"] = repo.get_order(conn, principal, order_id)
    if ticket_id:
        tickets = repo.find_tickets(conn, principal, {"ticket_id": ticket_id})
        data["tickets"] = tickets
    elif account_id and any(word in message.lower() for word in ["ticket", "sla", "issue", "support"]):
        data["tickets"] = repo.find_tickets(conn, principal, {})
    if account_id:
        data["account"] = repo.get_account(conn, principal, account_id)
    return data, ToolEvent(
        tool="structured_lookup",
        summary="Looked up account, order, or ticket data",
        data={key: value for key, value in data.items() if value},
    )


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _snapshot_time(conn: sqlite3.Connection) -> datetime | None:
    raw = repo.get_meta(conn, "snapshot_time")
    if not raw:
        return None
    match = re.search(r"(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2})", raw)
    if not match:
        return None
    snapshot = datetime.fromisoformat(match.group(1))
    if "Asia/Kolkata" in raw:
        return snapshot.replace(tzinfo=timezone(timedelta(hours=5, minutes=30)))
    return snapshot


def compute_tool(conn: sqlite3.Connection, structured: dict[str, Any]) -> tuple[dict[str, Any], ToolEvent | None]:
    order = structured.get("order")
    if not order:
        return {}, None

    output: dict[str, Any] = {}
    scheduled = _parse_dt(order.get("pickup_scheduled_at"))
    actual = _parse_dt(order.get("pickup_actual_at"))
    snapshot = _snapshot_time(conn)
    delay_reference = actual or snapshot
    if scheduled and delay_reference:
        delay_hours = (delay_reference.replace(tzinfo=None) - scheduled.replace(tzinfo=None)).total_seconds() / 3600
        if delay_hours >= 0:
            output["pickup_delay_hours"] = round(delay_hours, 2)
            output["carrier_fault"] = bool(order.get("carrier_fault"))
            output["customer_fault"] = bool(order.get("customer_fault"))
            output["delay_reference"] = "actual pickup" if actual else "dataset snapshot"

    created = _parse_dt(order.get("created_at"))
    cancel_requested = _parse_dt(order.get("cancellation_requested_at"))
    if created and cancel_requested:
        hours_after_booking = (
            cancel_requested.replace(tzinfo=None) - created.replace(tzinfo=None)
        ).total_seconds() / 3600
        output["hours_after_booking_at_cancellation"] = round(hours_after_booking, 2)

    if not output:
        return {}, None

    return output, ToolEvent(
        tool="compute",
        summary="Calculated time windows from structured data",
        data=output,
    )


def prepare_escalation_tool(
    conn: sqlite3.Connection,
    principal: Principal,
    account_id: str | None,
    message: str,
    structured: dict[str, Any],
) -> tuple[PendingAction, ToolEvent]:
    order = structured.get("order") or {}
    tickets = structured.get("tickets") or []
    ticket = tickets[0] if tickets else {}
    summary = message.strip()
    if len(summary) > 280:
        summary = summary[:277] + "..."

    action_id = f"esc_{uuid4().hex[:12]}"
    confirmation_token = secrets.token_urlsafe(24)
    payload = {
        "summary": summary,
        "order_id": order.get("order_id"),
        "ticket_id": ticket.get("ticket_id"),
        "severity": ticket.get("severity") or "medium",
    }
    repo.create_pending_action(
        conn,
        principal,
        action_id=action_id,
        action_type="create_escalation",
        account_id=account_id or order.get("account_id") or ticket.get("account_id"),
        payload=payload,
        confirmation_token=confirmation_token,
    )
    conn.commit()
    action = PendingAction(
        action_id=action_id,
        action_type="create_escalation",
        account_id=account_id or order.get("account_id") or ticket.get("account_id"),
        summary=summary,
        confirmation_token=confirmation_token,
    )
    return action, ToolEvent(
        tool="prepare_action",
        summary="Prepared escalation and is waiting for user confirmation",
        data={"action_id": action_id, "action_type": "create_escalation"},
    )


def citations_from_chunks(chunks: list[dict[str, Any]]) -> list[Citation]:
    seen: set[tuple[str, str | None, int | None]] = set()
    citations: list[Citation] = []
    for chunk in chunks:
        key = (chunk["title"], chunk.get("section"), chunk.get("page"))
        if key in seen:
            continue
        seen.add(key)
        citations.append(
            Citation(
                title=chunk["title"],
                section=chunk.get("section"),
                page=chunk.get("page"),
                authority_tier=chunk["authority_tier"],
                status=chunk["status"],
                scope=chunk["scope"],
            )
        )
    return citations

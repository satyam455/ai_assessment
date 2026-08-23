from __future__ import annotations

from app.agent.service import answer_chat


def test_multi_step_order_question_uses_tools_and_citations(conn, support_agent):
    response = answer_chat(conn, support_agent, "Can Northstar cancel ORD-1001 without a cancellation fee?")
    tool_names = [event.tool for event in response.tool_events]
    assert "structured_lookup" in tool_names
    assert "document_search" in tool_names
    assert "compute" in tool_names
    assert response.citations
    assert response.confidence in {"medium", "high"}
    assert response.verdict.startswith("Yes.")
    assert "without a cancellation fee" in response.verdict


def test_deprecated_policy_is_not_enough_for_final_answer(conn, support_agent):
    response = answer_chat(conn, support_agent, "What did the deprecated v2 policy say?")
    assert response.confidence == "low"
    assert response.escalation_recommended is True


def test_service_credit_question_can_use_sop_and_computation(conn, support_agent):
    response = answer_chat(
        conn,
        support_agent,
        "A pickup is three hours late because of carrier fault for ORD-1001. Should I get a service credit?",
    )
    assert any(citation.title == "Cancellation and Service Credit SOP v4" for citation in response.citations)
    assert any(event.tool == "compute" for event in response.tool_events)
    assert response.verdict.startswith("Yes.")
    assert "service credit" in response.verdict


def test_account_description_can_use_structured_account_data(conn, support_agent):
    response = answer_chat(conn, support_agent, "what is Northstar?")
    assert "Northstar" in response.verdict
    assert response.confidence == "high"


def test_parcelpilot_description_is_answered_cleanly(conn, support_agent):
    response = answer_chat(conn, support_agent, "what is ParcelPilot?")
    assert response.verdict.startswith("ParcelPilot is a B2B logistics platform")
    assert response.confidence == "high"


def test_unrelated_question_is_declined(conn, support_agent):
    response = answer_chat(conn, support_agent, "who won the cricket match yesterday?")
    assert response.verdict == "I can only help with ParcelPilot support questions."
    assert response.confidence == "high"


def test_historical_northstar_cancellation_guidance_is_rejected(conn, support_agent):
    response = answer_chat(conn, support_agent, "TKT-450 says Northstar should pay INR 250 after 30 minutes. Is that correct now?")
    assert response.verdict.startswith("No.")
    assert response.confidence == "high"
    assert "historical" in response.reasoning.lower()


def test_bulk_upload_known_issue_not_plan_limit(conn, support_agent):
    response = answer_chat(conn, support_agent, "LumenWorks bulk upload fails for 4200 rows. Is Growth limited to 3000 rows?")
    assert response.verdict == "No. Growth is not limited to 3,000 rows."
    assert response.confidence == "high"
    assert "KI-208" in response.reasoning


def test_swiftship_booked_after_pickup_known_issue(conn, support_agent):
    response = answer_chat(conn, support_agent, "SwiftShip order still shows BOOKED after driver pickup. What should support do?")
    assert response.verdict.startswith("Verify carrier status")
    assert response.confidence == "high"
    assert "KI-211" in response.reasoning

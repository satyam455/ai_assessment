from __future__ import annotations

import pytest

from app.agent.tools import prepare_escalation_tool
from app.data.repositories import commit_escalation


def test_commit_requires_confirmation_token(conn, support_agent):
    action, _ = prepare_escalation_tool(
        conn,
        support_agent,
        "NORTHSTAR",
        "Escalate this late pickup",
        {"order": {"order_id": "ORD-1001", "account_id": "NORTHSTAR"}},
    )
    with pytest.raises(PermissionError):
        commit_escalation(conn, support_agent, action.action_id, "wrong-token")


def test_confirmed_escalation_is_created(conn, support_agent):
    action, _ = prepare_escalation_tool(
        conn,
        support_agent,
        "NORTHSTAR",
        "Escalate this late pickup",
        {"order": {"order_id": "ORD-1001", "account_id": "NORTHSTAR"}},
    )
    escalation = commit_escalation(conn, support_agent, action.action_id, action.confirmation_token)
    assert escalation["account_id"] == "NORTHSTAR"
    assert escalation["summary"] == "Escalate this late pickup"

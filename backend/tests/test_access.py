from __future__ import annotations

from app.data.repositories import get_order, search_documents


def test_scoped_support_agent_cannot_read_other_account_order(conn, lumen_support_agent):
    assert get_order(conn, lumen_support_agent, "ORD-1001") is None


def test_scoped_support_document_search_drops_other_account_agreement(conn, lumen_support_agent):
    chunks = search_documents(conn, lumen_support_agent, "Northstar cancellation", account_id="NORTHSTAR")
    assert all(chunk["scope"] != "account:NORTHSTAR" for chunk in chunks)


def test_support_agent_can_read_cross_account_order(conn, support_agent):
    order = get_order(conn, support_agent, "ORD-1001")
    assert order is not None
    assert order["account_id"] == "NORTHSTAR"

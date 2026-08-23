from __future__ import annotations

import sqlite3

import pytest

from app.auth.context import Principal
from app.data.db import init_db
from app.data.repositories import insert_document_chunk, upsert_account, upsert_order, upsert_ticket


@pytest.fixture()
def conn() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    init_db(db)
    upsert_account(db, {"account_id": "NORTHSTAR", "account_name": "Northstar Logistics", "tier": "enterprise", "support_plan": "premium"})
    upsert_account(db, {"account_id": "LUMENWORKS", "account_name": "LumenWorks", "tier": "standard", "support_plan": "standard"})
    upsert_order(
        db,
        {
            "order_id": "ORD-1001",
            "account_id": "NORTHSTAR",
            "carrier": "TestCarrier",
            "status": "booked",
            "service_level": "standard",
            "order_value": 1000.0,
            "created_at": "2026-01-01T09:00:00+00:00",
            "pickup_scheduled_at": "2026-01-02T09:00:00+00:00",
            "pickup_window_start": "2026-01-02T08:00:00+00:00",
            "pickup_actual_at": "2026-01-02T12:00:00+00:00",
            "cancellation_requested_at": "2026-01-01T20:00:00+00:00",
            "carrier_fault": 1,
            "customer_fault": 0,
            "notes": "Fixture order",
        },
    )
    upsert_order(
        db,
        {
            "order_id": "ORD-2001",
            "account_id": "LUMENWORKS",
            "carrier": "OtherCarrier",
            "status": "in_transit",
            "service_level": "standard",
            "order_value": 500.0,
            "created_at": "2026-01-03T09:00:00+00:00",
            "pickup_scheduled_at": None,
            "pickup_window_start": None,
            "pickup_actual_at": None,
            "cancellation_requested_at": None,
            "carrier_fault": 0,
            "customer_fault": 0,
            "notes": "Fixture order",
        },
    )
    upsert_ticket(
        db,
        {
            "ticket_id": "T-3001",
            "account_id": "NORTHSTAR",
            "order_id": "ORD-1001",
            "subject": "Late pickup",
            "category": "pickup_delay",
            "severity": "high",
            "status": "open",
            "created_at": "2026-01-02T12:10:00+00:00",
            "resolved_at": None,
            "resolution": None,
        },
    )
    chunks = [
        {
            "chunk_id": "northstar-cancel",
            "doc_id": "05_Northstar",
            "title": "Northstar Logistics Enterprise Agreement",
            "section": "Cancellation",
            "page": 4,
            "body": "Northstar may cancel without a cancellation fee within 12 hours of booking if carrier pickup has not occurred.",
            "authority_tier": 1,
            "scope": "account:NORTHSTAR",
            "status": "current",
            "effective_date": None,
        },
        {
            "chunk_id": "current-credit",
            "doc_id": "03_SOP",
            "title": "Cancellation and Service Credit SOP v4",
            "section": "Service credits",
            "page": 2,
            "body": "For carrier fault pickup delays of three hours or more, support may grant a service credit if the order record confirms carrier fault.",
            "authority_tier": 2,
            "scope": "global",
            "status": "current",
            "effective_date": None,
        },
        {
            "chunk_id": "old-policy",
            "doc_id": "02_v2",
            "title": "Support Policy v2 DEPRECATED",
            "section": "Old cancellation rule",
            "page": 1,
            "body": "Old policy allowed fee-free cancellation within 24 hours. This document is deprecated.",
            "authority_tier": 4,
            "scope": "global",
            "status": "deprecated",
            "effective_date": None,
        },
    ]
    for chunk in chunks:
        insert_document_chunk(db, chunk)
    db.commit()
    yield db
    db.close()


@pytest.fixture()
def support_agent() -> Principal:
    return Principal(user_id="agent-1", role="support_agent")


@pytest.fixture()
def lumen_support_agent() -> Principal:
    return Principal(user_id="agent-lumen", role="support_agent", account_id="LUMENWORKS")

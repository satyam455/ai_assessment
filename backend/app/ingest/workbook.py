from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from app.data.repositories import set_meta, upsert_account, upsert_order, upsert_ticket


ALIASES = {
    "account_id": ["account_id", "account id", "customer_id", "customer id", "customer", "account"],
    "account_name": ["account_name", "account name", "customer_name", "customer name", "name"],
    "order_id": ["order_id", "order id", "shipment_id", "shipment id", "ord id"],
    "ticket_id": ["ticket_id", "ticket id", "case_id", "case id"],
    "order_value": ["order_value", "order value", "shipment_value", "shipment fee inr", "amount", "value"],
    "created_at": ["created_at", "created at", "created", "booked at", "booked_at", "booking_time", "booking time", "opened_at"],
    "pickup_scheduled_at": [
        "pickup_scheduled_at",
        "scheduled pickup",
        "pickup scheduled",
        "pickup_scheduled",
        "pickup window end",
        "pickup_window_end",
    ],
    "pickup_window_start": ["pickup window start", "pickup_window_start"],
    "pickup_actual_at": ["pickup_actual_at", "pickup actual at", "actual pickup", "pickup actual", "pickup_actual"],
    "cancellation_requested_at": [
        "cancellation_requested_at",
        "cancellation requested at",
        "cancel requested",
        "cancellation requested",
    ],
    "carrier_fault": ["carrier_fault", "carrier fault", "fault", "carrier responsible"],
    "customer_fault": ["customer_fault", "customer fault", "customer responsible"],
    "resolved_at": ["resolved_at", "resolved at", "closed_at", "closed at"],
}


def _normalise_header(value: Any) -> str:
    return str(value or "").strip().lower().replace("\n", " ").replace("_", " ")


def _value(row: dict[str, Any], key: str, default: Any = None) -> Any:
    headers = ALIASES.get(key, [key])
    for header in headers:
        if header in row and row[header] not in (None, ""):
            return row[header]
    return default


def _as_text(value: Any) -> str | None:
    if value in (None, ""):
        return None
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value).strip()


def _as_bool(value: Any) -> int:
    if isinstance(value, bool):
        return int(value)
    return 1 if str(value).strip().lower() in {"yes", "true", "1", "carrier", "carrier_fault"} else 0


def _as_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(str(value).replace(",", ""))
    except ValueError:
        return None


def _rows(ws) -> list[dict[str, Any]]:
    raw_rows = list(ws.iter_rows(values_only=True))
    if not raw_rows:
        return []
    headers = [_normalise_header(value) for value in raw_rows[0]]
    rows = []
    for values in raw_rows[1:]:
        row = {headers[index]: value for index, value in enumerate(values) if index < len(headers)}
        if any(value not in (None, "") for value in row.values()):
            rows.append(row)
    return rows


def _sheet_kind(title: str) -> str:
    lower = title.lower()
    if "readme" in lower or "meta" in lower:
        return "meta"
    if "account" in lower or "customer" in lower:
        return "accounts"
    if "order" in lower or "shipment" in lower:
        return "orders"
    if "ticket" in lower or "case" in lower or "support" in lower:
        return "tickets"
    return "unknown"


def ingest_workbook(conn, path: Path) -> dict[str, int]:
    wb = load_workbook(path, data_only=True)
    counts = {"accounts": 0, "orders": 0, "tickets": 0}

    for ws in wb.worksheets:
        kind = _sheet_kind(ws.title)
        rows = _rows(ws)
        if kind == "meta":
            for row in rows:
                text = " ".join(str(value) for value in row.values() if value is not None)
                if "snapshot" in text.lower():
                    set_meta(conn, "snapshot_time", text)
            continue

        if kind == "accounts":
            for row in rows:
                account_id = _as_text(_value(row, "account_id")) or _as_text(_value(row, "account_name"))
                account_name = _as_text(_value(row, "account_name")) or account_id
                if not account_id or not account_name:
                    continue
                upsert_account(
                    conn,
                    {
                        "account_id": account_id.upper().replace(" ", "_"),
                        "account_name": account_name,
                        "tier": _as_text(row.get("tier")),
                        "support_plan": _as_text(row.get("support plan") or row.get("support_plan") or row.get("plan")),
                    },
                )
                counts["accounts"] += 1

        if kind == "orders":
            for row in rows:
                order_id = _as_text(_value(row, "order_id"))
                account_id = _as_text(_value(row, "account_id"))
                if not order_id or not account_id:
                    continue
                account_id = account_id.upper().replace(" ", "_")
                upsert_account(
                    conn,
                    {"account_id": account_id, "account_name": account_id, "tier": None, "support_plan": None},
                )
                upsert_order(
                    conn,
                    {
                        "order_id": order_id.upper(),
                        "account_id": account_id,
                        "carrier": _as_text(row.get("carrier")),
                        "status": _as_text(row.get("status")),
                        "service_level": _as_text(row.get("service level") or row.get("service_level") or row.get("plan")),
                        "order_value": _as_float(_value(row, "order_value")),
                        "created_at": _as_text(_value(row, "created_at")),
                        "pickup_scheduled_at": _as_text(_value(row, "pickup_scheduled_at")),
                        "pickup_window_start": _as_text(_value(row, "pickup_window_start")),
                        "pickup_actual_at": _as_text(_value(row, "pickup_actual_at")),
                        "cancellation_requested_at": _as_text(_value(row, "cancellation_requested_at")),
                        "carrier_fault": _as_bool(_value(row, "carrier_fault")),
                        "customer_fault": _as_bool(_value(row, "customer_fault")),
                        "notes": _as_text(row.get("notes")),
                    },
                )
                counts["orders"] += 1

        if kind == "tickets":
            for row in rows:
                ticket_id = _as_text(_value(row, "ticket_id"))
                account_id = _as_text(_value(row, "account_id"))
                if not ticket_id or not account_id:
                    continue
                account_id = account_id.upper().replace(" ", "_")
                upsert_account(
                    conn,
                    {"account_id": account_id, "account_name": account_id, "tier": None, "support_plan": None},
                )
                upsert_ticket(
                    conn,
                    {
                        "ticket_id": ticket_id.upper(),
                        "account_id": account_id,
                        "order_id": _as_text(_value(row, "order_id")),
                        "subject": _as_text(row.get("subject") or row.get("title")),
                        "category": _as_text(row.get("category") or row.get("issue type")),
                        "severity": _as_text(row.get("severity") or row.get("priority")),
                        "status": _as_text(row.get("status")),
                        "created_at": _as_text(_value(row, "created_at")),
                        "resolved_at": _as_text(_value(row, "resolved_at")),
                        "resolution": _as_text(
                            row.get("resolution") or row.get("historical resolution") or row.get("answer") or row.get("notes")
                        ),
                    },
                )
                counts["tickets"] += 1

    conn.commit()
    return counts

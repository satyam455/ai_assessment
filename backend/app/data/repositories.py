from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

from app.auth.context import Principal


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row else None


def set_meta(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO meta(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )


def get_meta(conn: sqlite3.Connection, key: str) -> str | None:
    row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def upsert_account(conn: sqlite3.Connection, account: dict[str, Any]) -> None:
    conn.execute(
        """
        INSERT INTO accounts(account_id, account_name, tier, support_plan)
        VALUES(:account_id, :account_name, :tier, :support_plan)
        ON CONFLICT(account_id) DO UPDATE SET
          account_name = CASE
            WHEN excluded.account_name IS NOT NULL AND excluded.account_name != excluded.account_id THEN excluded.account_name
            WHEN accounts.account_name IS NULL OR accounts.account_name = accounts.account_id THEN excluded.account_name
            ELSE accounts.account_name
          END,
          tier = COALESCE(excluded.tier, accounts.tier),
          support_plan = COALESCE(excluded.support_plan, accounts.support_plan)
        """,
        account,
    )


def upsert_order(conn: sqlite3.Connection, order: dict[str, Any]) -> None:
    conn.execute(
        """
        INSERT INTO orders(
          order_id, account_id, carrier, status, service_level, order_value, created_at,
          pickup_scheduled_at, pickup_window_start, pickup_actual_at, cancellation_requested_at,
          carrier_fault, customer_fault, notes
        )
        VALUES(
          :order_id, :account_id, :carrier, :status, :service_level, :order_value, :created_at,
          :pickup_scheduled_at, :pickup_window_start, :pickup_actual_at, :cancellation_requested_at,
          :carrier_fault, :customer_fault, :notes
        )
        ON CONFLICT(order_id) DO UPDATE SET
          account_id = excluded.account_id,
          carrier = excluded.carrier,
          status = excluded.status,
          service_level = excluded.service_level,
          order_value = excluded.order_value,
          created_at = excluded.created_at,
          pickup_scheduled_at = excluded.pickup_scheduled_at,
          pickup_window_start = excluded.pickup_window_start,
          pickup_actual_at = excluded.pickup_actual_at,
          cancellation_requested_at = excluded.cancellation_requested_at,
          carrier_fault = excluded.carrier_fault,
          customer_fault = excluded.customer_fault,
          notes = excluded.notes
        """,
        order,
    )


def clear_ingested_data(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM document_chunks_fts")
    conn.execute("DELETE FROM document_chunks")
    conn.execute("DELETE FROM tickets")
    conn.execute("DELETE FROM orders")
    conn.execute("DELETE FROM accounts")
    conn.execute("DELETE FROM meta")


def upsert_ticket(conn: sqlite3.Connection, ticket: dict[str, Any]) -> None:
    conn.execute(
        """
        INSERT INTO tickets(
          ticket_id, account_id, order_id, subject, category, severity, status,
          created_at, resolved_at, resolution
        )
        VALUES(
          :ticket_id, :account_id, :order_id, :subject, :category, :severity, :status,
          :created_at, :resolved_at, :resolution
        )
        ON CONFLICT(ticket_id) DO UPDATE SET
          account_id = excluded.account_id,
          order_id = excluded.order_id,
          subject = excluded.subject,
          category = excluded.category,
          severity = excluded.severity,
          status = excluded.status,
          created_at = excluded.created_at,
          resolved_at = excluded.resolved_at,
          resolution = excluded.resolution
        """,
        ticket,
    )


def insert_document_chunk(conn: sqlite3.Connection, chunk: dict[str, Any]) -> None:
    conn.execute(
        """
        INSERT OR REPLACE INTO document_chunks(
          chunk_id, doc_id, title, section, page, body, authority_tier, scope, status, effective_date
        )
        VALUES(
          :chunk_id, :doc_id, :title, :section, :page, :body, :authority_tier, :scope, :status, :effective_date
        )
        """,
        chunk,
    )
    conn.execute(
        """
        INSERT INTO document_chunks_fts(chunk_id, title, section, body)
        VALUES(:chunk_id, :title, :section, :body)
        """,
        chunk,
    )


def _scope_clause(principal: Principal, alias: str = "") -> tuple[str, list[Any]]:
    prefix = f"{alias}." if alias else ""
    if principal.role in {"customer", "support_agent"} and principal.account_id:
        return f" AND {prefix}account_id = ?", [principal.account_id]
    return "", []


def get_account(conn: sqlite3.Connection, principal: Principal, account_id: str) -> dict[str, Any] | None:
    if not principal.can_read_account(account_id):
        return None
    return row_to_dict(conn.execute("SELECT * FROM accounts WHERE account_id = ?", (account_id,)).fetchone())


def find_account_by_name(conn: sqlite3.Connection, principal: Principal, name: str) -> dict[str, Any] | None:
    rows = conn.execute(
        "SELECT * FROM accounts WHERE lower(account_name) LIKE lower(?) OR lower(account_id) LIKE lower(?)",
        (f"%{name}%", f"%{name}%"),
    ).fetchall()
    for row in rows:
        account = dict(row)
        if principal.can_read_account(account["account_id"]):
            return account
    return None


def list_accessible_accounts(conn: sqlite3.Connection, principal: Principal) -> list[dict[str, Any]]:
    if principal.role == "ops_lead" or (principal.role == "support_agent" and principal.account_id is None):
        rows = conn.execute("SELECT * FROM accounts ORDER BY account_name").fetchall()
    elif principal.account_id:
        rows = conn.execute("SELECT * FROM accounts WHERE account_id = ?", (principal.account_id,)).fetchall()
    else:
        rows = []
    return [dict(row) for row in rows]


def get_order(conn: sqlite3.Connection, principal: Principal, order_id: str) -> dict[str, Any] | None:
    clause, params = _scope_clause(principal)
    row = conn.execute(f"SELECT * FROM orders WHERE order_id = ?{clause}", [order_id, *params]).fetchone()
    return row_to_dict(row)


def find_tickets(conn: sqlite3.Connection, principal: Principal, filters: dict[str, Any]) -> list[dict[str, Any]]:
    where = ["1=1"]
    params: list[Any] = []
    if filters.get("ticket_id"):
        where.append("ticket_id = ?")
        params.append(filters["ticket_id"])
    if filters.get("order_id"):
        where.append("order_id = ?")
        params.append(filters["order_id"])
    if filters.get("category"):
        where.append("lower(category) LIKE lower(?)")
        params.append(f"%{filters['category']}%")
    clause, scoped_params = _scope_clause(principal)
    sql = f"SELECT * FROM tickets WHERE {' AND '.join(where)}{clause} ORDER BY created_at DESC LIMIT 25"
    return [dict(row) for row in conn.execute(sql, [*params, *scoped_params]).fetchall()]


def search_documents(
    conn: sqlite3.Connection, principal: Principal, query: str, account_id: str | None = None, limit: int = 6
) -> list[dict[str, Any]]:
    scopes = ["global"]
    if account_id and principal.can_read_account(account_id):
        scopes.append(f"account:{account_id}")
    elif principal.account_id:
        scopes.append(f"account:{principal.account_id}")
    elif principal.role in {"support_agent", "ops_lead"}:
        scopes.append("account:%")

    scope_predicates = []
    params: list[Any] = []
    for scope in scopes:
        if scope.endswith("%"):
            scope_predicates.append("dc.scope LIKE ?")
        else:
            scope_predicates.append("dc.scope = ?")
        params.append(scope)

    match_query = " OR ".join(token for token in query.replace("-", " ").split() if len(token) > 2) or query
    rows: list[sqlite3.Row] = []
    try:
        rows = conn.execute(
            f"""
            SELECT dc.*, bm25(document_chunks_fts) AS score
            FROM document_chunks_fts
            JOIN document_chunks dc ON dc.chunk_id = document_chunks_fts.chunk_id
            WHERE document_chunks_fts MATCH ?
              AND ({' OR '.join(scope_predicates)})
            ORDER BY dc.authority_tier ASC, score ASC
            LIMIT ?
            """,
            [match_query, *params, limit],
        ).fetchall()
    except sqlite3.OperationalError:
        rows = []

    if not rows:
        like_terms = [token for token in query.replace("-", " ").split() if len(token) > 2]
        like_clause = " OR ".join(
            "lower(dc.body || ' ' || dc.title || ' ' || ifnull(dc.section, '')) LIKE lower(?)"
            for _ in like_terms
        )
        if not like_clause:
            like_clause = "lower(dc.body || ' ' || dc.title || ' ' || ifnull(dc.section, '')) LIKE lower(?)"
            like_terms = [query]
        rows = conn.execute(
            f"""
            SELECT dc.*, 0 AS score
            FROM document_chunks dc
            WHERE ({like_clause})
              AND ({' OR '.join(scope_predicates)})
            ORDER BY dc.authority_tier ASC
            LIMIT ?
            """,
            [*(f"%{term}%" for term in like_terms), *params, limit],
        ).fetchall()
    return [dict(row) for row in rows]


def create_pending_action(
    conn: sqlite3.Connection,
    principal: Principal,
    action_id: str,
    action_type: str,
    account_id: str | None,
    payload: dict[str, Any],
    confirmation_token: str,
) -> None:
    if not principal.can_write_actions:
        raise PermissionError("This role cannot create actions")
    if account_id and not principal.can_read_account(account_id):
        raise PermissionError("Account is outside principal scope")
    conn.execute(
        """
        INSERT INTO pending_actions(action_id, action_type, account_id, payload_json, created_by, confirmation_token)
        VALUES(?, ?, ?, ?, ?, ?)
        """,
        (action_id, action_type, account_id, json.dumps(payload), principal.user_id, confirmation_token),
    )


def commit_escalation(
    conn: sqlite3.Connection, principal: Principal, action_id: str, confirmation_token: str
) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM pending_actions WHERE action_id = ?", (action_id,)).fetchone()
    if not row:
        raise LookupError("Pending action not found")
    action = dict(row)
    if action["committed_at"]:
        raise ValueError("Action already committed")
    if action["confirmation_token"] != confirmation_token:
        raise PermissionError("Confirmation token is invalid")
    if action["account_id"] and not principal.can_read_account(action["account_id"]):
        raise PermissionError("Account is outside principal scope")
    if action["action_type"] != "create_escalation":
        raise ValueError("Unsupported action type")

    payload = json.loads(action["payload_json"])
    created_at = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """
        INSERT INTO escalations(
          escalation_id, account_id, ticket_id, order_id, severity, summary, created_by, created_at
        )
        VALUES(?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            action_id,
            action["account_id"],
            payload.get("ticket_id"),
            payload.get("order_id"),
            payload.get("severity", "medium"),
            payload["summary"],
            principal.user_id,
            created_at,
        ),
    )
    conn.execute(
        "UPDATE pending_actions SET committed_at = ? WHERE action_id = ?", (created_at, action_id)
    )
    conn.commit()
    return {
        "escalation_id": action_id,
        "account_id": action["account_id"],
        "ticket_id": payload.get("ticket_id"),
        "order_id": payload.get("order_id"),
        "severity": payload.get("severity", "medium"),
        "summary": payload["summary"],
        "created_at": created_at,
    }

from __future__ import annotations

import sqlite3
from pathlib import Path

from app.core.config import DB_PATH, ensure_data_dirs


def connect(db_path: Path | str | None = None) -> sqlite3.Connection:
    ensure_data_dirs()
    path = Path(db_path) if db_path else DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS accounts (
            account_id TEXT PRIMARY KEY,
            account_name TEXT NOT NULL,
            tier TEXT,
            support_plan TEXT
        );

        CREATE TABLE IF NOT EXISTS orders (
            order_id TEXT PRIMARY KEY,
            account_id TEXT NOT NULL,
            carrier TEXT,
            status TEXT,
            service_level TEXT,
            order_value REAL,
            created_at TEXT,
          pickup_scheduled_at TEXT,
          pickup_window_start TEXT,
          pickup_actual_at TEXT,
          cancellation_requested_at TEXT,
          carrier_fault INTEGER DEFAULT 0,
          customer_fault INTEGER DEFAULT 0,
          notes TEXT,
          FOREIGN KEY (account_id) REFERENCES accounts(account_id)
        );

        CREATE INDEX IF NOT EXISTS idx_orders_account ON orders(account_id);

        CREATE TABLE IF NOT EXISTS tickets (
            ticket_id TEXT PRIMARY KEY,
            account_id TEXT NOT NULL,
            order_id TEXT,
            subject TEXT,
            category TEXT,
            severity TEXT,
            status TEXT,
            created_at TEXT,
            resolved_at TEXT,
            resolution TEXT,
            FOREIGN KEY (account_id) REFERENCES accounts(account_id)
        );

        CREATE INDEX IF NOT EXISTS idx_tickets_account ON tickets(account_id);

        CREATE TABLE IF NOT EXISTS document_chunks (
            chunk_id TEXT PRIMARY KEY,
            doc_id TEXT NOT NULL,
            title TEXT NOT NULL,
            section TEXT,
            page INTEGER,
            body TEXT NOT NULL,
            authority_tier INTEGER NOT NULL,
            scope TEXT NOT NULL,
            status TEXT NOT NULL,
            effective_date TEXT
        );

        CREATE VIRTUAL TABLE IF NOT EXISTS document_chunks_fts USING fts5(
            chunk_id UNINDEXED,
            title,
            section,
            body
        );

        CREATE TABLE IF NOT EXISTS pending_actions (
            action_id TEXT PRIMARY KEY,
            action_type TEXT NOT NULL,
            account_id TEXT,
            payload_json TEXT NOT NULL,
            created_by TEXT NOT NULL,
            confirmation_token TEXT NOT NULL,
            committed_at TEXT
        );

        CREATE TABLE IF NOT EXISTS escalations (
            escalation_id TEXT PRIMARY KEY,
            account_id TEXT,
            ticket_id TEXT,
            order_id TEXT,
            severity TEXT,
            summary TEXT NOT NULL,
            created_by TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        """
    )
    _ensure_column(conn, "orders", "pickup_window_start", "TEXT")
    _ensure_column(conn, "orders", "customer_fault", "INTEGER DEFAULT 0")
    _ensure_column(conn, "orders", "notes", "TEXT")
    conn.commit()


def _ensure_column(conn: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in existing:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

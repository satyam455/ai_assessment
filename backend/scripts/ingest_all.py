from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.config import RAW_DATA_DIR, ensure_data_dirs
from app.data.db import connect, init_db
from app.data.repositories import clear_ingested_data
from app.ingest.documents import ingest_pdfs
from app.ingest.workbook import ingest_workbook


def main() -> None:
    ensure_data_dirs()
    with connect() as conn:
        init_db(conn)
        clear_ingested_data(conn)
        pdf_count = ingest_pdfs(conn, RAW_DATA_DIR)
        workbook_paths = sorted(RAW_DATA_DIR.glob("*.xlsx"))
        workbook_counts = {"accounts": 0, "orders": 0, "tickets": 0}
        if workbook_paths:
            workbook_counts = ingest_workbook(conn, workbook_paths[0])
        print(f"Loaded {pdf_count} document chunks")
        print(f"Loaded workbook rows: {workbook_counts}")
        if not workbook_paths:
            print("No workbook found in data/raw")


if __name__ == "__main__":
    main()

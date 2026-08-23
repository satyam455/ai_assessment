from __future__ import annotations

import os
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[2]
REPO_DIR = ROOT_DIR.parent
DATA_DIR = REPO_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
DB_PATH = Path(os.getenv("PARCELPILOT_DB_PATH", PROCESSED_DATA_DIR / "parcelpilot.db"))

AUTH_SECRET = os.getenv("PARCELPILOT_AUTH_SECRET", "local-dev-secret")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")


def ensure_data_dirs() -> None:
    RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)

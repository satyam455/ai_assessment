from __future__ import annotations

import re
from pathlib import Path
from uuid import uuid5, NAMESPACE_URL

from pypdf import PdfReader

from app.data.repositories import insert_document_chunk


DOC_RULES = [
    ("Northstar", 1, "account:ACCT-001", "current"),
    ("LumenWorks", 1, "account:ACCT-002", "current"),
    ("v3_CURRENT", 2, "global", "current"),
    ("SOP", 2, "global", "current"),
    ("Operations_Guide", 3, "global", "current"),
    ("Known_Issues", 3, "global", "current"),
    ("v2_DEPRECATED", 4, "global", "deprecated"),
]


def classify_document(path: Path) -> tuple[int, str, str]:
    name = path.name
    for marker, tier, scope, status in DOC_RULES:
        if marker.lower() in name.lower():
            return tier, scope, status
    return 3, "global", "current"


def clean_title(path: Path) -> str:
    return re.sub(r"^\d+_", "", path.stem).replace("_", " ")


def chunk_text(text: str, max_words: int = 450, overlap: int = 60) -> list[str]:
    words = text.split()
    if not words:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(words):
        end = min(start + max_words, len(words))
        chunks.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start = max(0, end - overlap)
    return chunks


def guess_section(text: str) -> str | None:
    first = text.strip().splitlines()[0] if text.strip() else ""
    if len(first) < 90 and re.search(r"[A-Za-z]", first):
        return first
    match = re.search(r"\b(section|clause|policy|credit|cancellation|sla)[^\n.]{0,80}", text, re.I)
    return match.group(0).strip() if match else None


def ingest_pdf(conn, path: Path) -> int:
    tier, scope, status = classify_document(path)
    title = clean_title(path)
    reader = PdfReader(str(path))
    count = 0
    for page_index, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        for chunk_index, body in enumerate(chunk_text(text), start=1):
            chunk_id = str(uuid5(NAMESPACE_URL, f"{path.name}:{page_index}:{chunk_index}:{body[:80]}"))
            insert_document_chunk(
                conn,
                {
                    "chunk_id": chunk_id,
                    "doc_id": path.stem,
                    "title": title,
                    "section": guess_section(body),
                    "page": page_index,
                    "body": body,
                    "authority_tier": tier,
                    "scope": scope,
                    "status": status,
                    "effective_date": None,
                },
            )
            count += 1
    conn.commit()
    return count


def ingest_pdfs(conn, raw_dir: Path) -> int:
    total = 0
    for path in sorted(raw_dir.glob("*.pdf")):
        total += ingest_pdf(conn, path)
    return total

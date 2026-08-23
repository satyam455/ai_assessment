# ParcelPilot Support Agent

Internal AI support assistant for the CalQuity ParcelPilot assessment.

The app is intentionally scoped around the highest-risk parts of the brief: source reliability, role-scoped data access, multi-step support questions, and confirmation before any write.

## What is included

- FastAPI backend with role-scoped tools.
- Next.js chat UI with tool traces, citations, and confirmation cards.
- PDF/XLSX ingestion scripts for the supplied data pack.
- SQLite storage for parsed operational data, document chunks, pending actions, and mock escalations.
- Tests for access control, confirmation before actions, source reliability, and multi-step behavior.

## Data pack

Place the supplied files here:

```text
data/raw/
  01_Support_Policy_v3_CURRENT.pdf
  02_Support_Policy_v2_DEPRECATED.pdf
  03_Cancellation_and_Service_Credit_SOP_v4.pdf
  04_Product_Operations_Guide_and_Known_Issues.pdf
  05_Northstar_Logistics_Enterprise_Agreement.pdf
  06_LumenWorks_Service_Agreement.pdf
  ParcelPilot_Assessment_Data.xlsx
```

The repository does not include the assessment data pack.

## Backend setup

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/ingest_all.py
uvicorn app.main:app --reload --port 8000
```

Optional:

```bash
export OPENAI_API_KEY=...
export OPENAI_MODEL=gpt-4.1-mini
export PARCELPILOT_AUTH_SECRET=change-me
```

Without `OPENAI_API_KEY`, the backend still runs with deterministic answer drafting. That mode is useful for tests and local debugging, but the intended demo uses the OpenAI API.

## Frontend setup

```bash
cd frontend
npm install
NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev
```

Open `http://localhost:3000`.

## Useful demo questions

- Can Northstar cancel ORD-1001 without a cancellation fee? Explain why.
- A pickup is three hours late because of carrier fault. Should I get a service credit?
- Create an escalation for this high severity shipment issue.
- Show tickets close to SLA breach.

## Tests

```bash
cd backend
pytest
```

The tests use isolated temporary databases and do not require the real data pack.

## Known limitations

- PDF chunking is deliberately simple. It works for a take-home, but production would need better section parsing and table extraction.
- The Excel ingester maps common account/order/ticket column names. If the workbook uses unusual headers, add an alias in `backend/app/ingest/workbook.py`.
- The state-changing action is local and mocked. A production version would write to the real ticketing system with a full audit trail.

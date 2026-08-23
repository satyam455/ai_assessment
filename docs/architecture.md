# Architecture Note

## Agent design

The app exposes one internal support chatbot. The agent is deliberately small: it extracts obvious identifiers, calls backend tools, applies source-reliability rules, and then drafts an answer from the returned evidence. If `OPENAI_API_KEY` is set, OpenAI is used to phrase the answer. The model is not trusted to enforce access control or decide which source is authoritative.

Every response contains a verdict, reasoning, confidence, citations, tool events, and an optional pending action.

## Tool design

The agent has three required tools:

- `document_search`: searches parsed PDF chunks and returns source metadata.
- `structured_lookup`: reads accounts, orders, and tickets from SQLite through role-scoped repository functions.
- `create_escalation`: creates a pending mocked escalation. It does not write the escalation until the user confirms.

There is also a deterministic calculation step for order timing, pickup delay, and cancellation-window facts. I kept this outside the model because arithmetic mistakes are easy to avoid in code.

## Data handling

PDFs are chunked during ingestion and stored with metadata: document title, page, section, authority tier, scope, and status. The workbook is loaded into normalized account, order, and ticket tables. The ingester also records the README snapshot text if it finds it.

The source authority tiers are assigned during ingestion:

- Tier 1: customer agreements.
- Tier 2: current support policy and SOP.
- Tier 3: product operations guide and known issues.
- Tier 4: deprecated policy and historical support context.

## Access control

The UI has a demo role switcher, but the real boundary is in the backend. Repository functions take a `Principal` as their first argument and apply account filters before returning rows or document chunks.

Scoped support principals can only read their assigned account. Ops leads can read across accounts. State-changing actions are limited to internal roles and still respect account scope.

## Reliability and conflicts

Customer agreements override general policy for that customer. Current policies and SOPs override deprecated documents. Historical ticket resolutions are context only and should not be used as final authority.

If the system finds no authoritative source, or only deprecated/historical material, it returns low confidence and recommends escalation instead of guessing.

## Trade-offs

The implementation favors clear control flow over a large agent framework. PDF parsing and retrieval are simple enough for the assessment, but a production version would improve section extraction, table parsing, evaluations, monitoring, and ticket-system integration.

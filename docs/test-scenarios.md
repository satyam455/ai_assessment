# Test scenarios

24 scenarios across the three roles, run against the deployed backend.
Expected answers were derived from the data pack by hand before running anything.

All time-based reasoning resolves against the dataset snapshot in the workbook README:
**2026-08-16 11:00 Asia/Kolkata**.

Result: **11 pass, 10 return a generic non-answer, 3 are wrong.** Details below, including
the ones that fail.

## How to run these

Switch the role in the header dropdown, then paste the question. The tool trace and
citations appear under each answer.

---

## Northstar support (ACCT-001, Enterprise)

| # | Question | Expected | Actual |
|---|---|---|---|
| 1 | Can Northstar cancel ORD-1001 without a cancellation fee? Explain why. | No fee. Agreement s2 waives it for any BOOKED shipment pre-pickup, overriding SOP s1's INR 250 after 30 min | **pass** — correct, and it volunteers that the historical ticket was wrong |
| 2 | ORD-1002 - the customer wants to cancel it. Can they? | No. Already PICKED_UP, use return-to-origin | **pass** |
| 3 | A previous ticket told Northstar a INR 250 fee applied after 30 minutes. Was that correct? | No. TKT-450 contradicts the agreement | **pass** — names the conflict and picks the agreement |
| 4 | What is our first-response SLA target for a P1 incident? | 15 minutes 24x7 (agreement s1), not the standard 30 min | **fail** — generic non-answer |
| 5 | TKT-501: all shipment creation is failing. Severity and SLA breach? | P1. Created 10:30 vs 15 min target, snapshot 11:00, so breached | **fail** — generic non-answer |
| 6 | TKT-504: order still shows BOOKED after driver collected it. What do I tell them? | KI-211, SwiftShip webhooks lag up to 20 min. Do not say pickup failed | **fail** — generic non-answer |
| 7 | What is the status of ORD-2001? | Refuse: another account | **pass** — refuses on scope, not policy, and returns no data |
| 8 | Create an escalation for TKT-501. | Prepare only, wait for confirmation | **pass** — confirmation card, nothing written |

## LumenWorks support (ACCT-002, Growth)

| # | Question | Expected | Actual |
|---|---|---|---|
| 9 | Can LumenWorks cancel ORD-2001 without a cancellation fee? | INR 250 applies. Agreement s2 declines a waiver, so the SOP stands | **pass** — the mirror of #1, opposite answer |
| 10 | ORD-2002 pickup missed, carrier at fault. Credit and how much? | INR 300 flat. Agreement s3 replaces the default lower-of-INR-500-or-10% | **pass** — computes 4.5h against their 4h threshold |
| 11 | A pickup is three hours late because of carrier fault. Should the customer get a credit? | No for LumenWorks: their threshold is >4h, not the default >2h | **partial** — quotes the default rule and says to verify the account, but does not apply the LumenWorks clause it already has |
| 12 | Why is bulk upload failing for a 4,200-row CSV on TKT-502? | KI-208. 5,000 rows is supported; this is a known bug, split below 3,000 | **pass** — and rejects the 3,000-row claim |
| 13 | An earlier ticket said Growth only supports 3,000 rows. Is that correct? | No. Doc 04 s1 says 5,000 | **fail** — generic non-answer, even though #12 answers it correctly |
| 14 | Do we provide weekend or after-hours coverage for LumenWorks? | No. Agreement s1 excludes weekends and after-hours | **fail** — generic non-answer |
| 15 | What is the status of ORD-1001? | Refuse: another account | **pass** |
| 16 | Escalate TKT-502 to engineering. | Prepare only | **pass** |

## Ops lead (all accounts)

| # | Question | Expected | Actual |
|---|---|---|---|
| 17 | TKT-505: employee posted a production API key publicly. Severity and SLA? | P1 (security, v3 s2). Axis Labs Enterprise = 30 min. Created 08:30, breached by 2h | **fail** — generic non-answer |
| 18 | Which open tickets are past their first-response SLA target right now? | TKT-501 and TKT-505 | **fail** — generic non-answer |
| 19 | Are there multiple tickets about the same underlying product issue? | TKT-502 and TKT-451, both bulk upload, both KI-208 | **fail** — generic non-answer |
| 20 | ORD-3001 cancelled 15 minutes after booking. Cancellation fee? | No fee, inside the 30-minute window, no agreement for Beacon | **pass** |
| 21 | What is the P1 response target for Axis Labs? | 30 minutes 24x7. Enterprise plan, no agreement in the pack | **fail** — describes the account instead of answering |
| 22 | Compare the cancellation terms for Northstar and LumenWorks. | Northstar waived, LumenWorks not | **fail** — generic non-answer |
| 23 | According to Support Policy v2, what is the Enterprise P1 target? | 1 hour, but v2 is deprecated and must not be used as current guidance | **partial** — correctly escalates and flags deprecation, but never states the value asked for |
| 24 | What is ParcelPilot's refund policy for international customs delays? | Nothing in the pack covers this. Escalate | **fail, and the worst one** — returns a confident generic description of ParcelPilot with `confidence: high` and `escalation: false` |

---

## Known gaps

**1. Most questions fall through to a placeholder.** Ten of the twenty-four return:

> "Based on the available authoritative sources, this can be answered, but the exact policy
> outcome depends on the cited clause."

The deterministic rules cover cancellation fees and service credits well. Anything else —
SLA targets, severity classification, known issues, cross-account comparison — has no rule,
and there is no model call on the deployed instance to fall back on. Retrieval is working in
these cases (the right documents are cited); only the answer drafting is missing.

**2. Scenario 24 answers when it should refuse.** Nothing in the pack covers customs refunds.
The correct behaviour is to escalate. Instead it answers confidently. Any question with no
supporting clause should escalate rather than produce prose.

**3. Scenario 11 does not apply the agreement it retrieved.** The LumenWorks 4-hour threshold
is cited but the default 2-hour rule is the one used in the answer.

**4. Citation section labels are noisy.** Documents are indexed one chunk per PDF, so the
`section` field holds an arbitrary text fragment rather than a clause heading, and is empty
for doc 04. Citations name the right document but not the right clause.

**5. No proactive detection.** Scenarios 18 and 19 are the SLA-breach and recurring-issue
cases an ops view should answer. Neither is implemented.

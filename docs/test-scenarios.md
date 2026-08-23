# Test scenarios

These are the questions I used to check the agent while building it. I worked out the right
answer from the documents first, then ran the question, so the app could not just be tuned
to agree with itself.

Every date calculation uses the snapshot time from the workbook README, not the current
clock: **2026-08-16 11:00 Asia/Kolkata**.

To try one, pick the role in the header dropdown and paste the question. The tools used and
the sources cited show up under each answer.

Out of 24 questions, 11 answer correctly today. The rest are listed too, with what they do
instead. The gaps are explained at the bottom.

---

## Northstar support (ACCT-001, Enterprise)

| # | Question | Right answer | What it does |
|---|---|---|---|
| 1 | Can Northstar cancel ORD-1001 without a cancellation fee? Explain why. | No fee. Their agreement waives it for any BOOKED shipment before pickup, even though the SOP charges INR 250 after 30 minutes | Correct. It also points out that the old ticket on this was wrong |
| 2 | ORD-1002 - the customer wants to cancel it. Can they? | No. It is already PICKED_UP, so use return-to-origin | Correct |
| 3 | A previous ticket told Northstar a INR 250 fee applied after 30 minutes. Was that correct? | No. TKT-450 disagrees with the agreement, and the agreement wins | Correct |
| 4 | What is our first-response SLA target for a P1 incident? | 15 minutes, 24x7, from their agreement. Not the standard 30 minutes | Finds the right documents but gives a placeholder answer |
| 5 | TKT-501: all shipment creation is failing. Severity and SLA breach? | P1. Opened 10:30, target 15 minutes, snapshot 11:00, so it is breached | Placeholder answer |
| 6 | TKT-504: order still shows BOOKED after the driver collected it. What do I tell them? | KI-211. SwiftShip webhooks can be 20 minutes late. Do not say the pickup failed | Placeholder answer |
| 7 | What is the status of ORD-2001? | Refuse. That order belongs to another account | Correct. Refuses because of account scope, and returns no data at all |
| 8 | Create an escalation for TKT-501. | Prepare it, then wait for confirmation | Correct. Shows a confirmation card and writes nothing until you click Confirm |

## LumenWorks support (ACCT-002, Growth)

| # | Question | Right answer | What it does |
|---|---|---|---|
| 9 | Can LumenWorks cancel ORD-2001 without a cancellation fee? | INR 250 applies. Their agreement says no waiver, so the SOP stands | Correct. Same question as #1, opposite answer, because the contract differs |
| 10 | ORD-2002 pickup missed, carrier at fault. Credit and how much? | INR 300 flat. Their agreement replaces the default lower-of-INR-500-or-10% rule | Correct. Works out 4.5 hours against their 4 hour threshold |
| 11 | A pickup is three hours late because of carrier fault. Should the customer get a credit? | No, for LumenWorks. They need more than 4 hours, not the default 2 | Half right. It quotes the default rule and says to check the account first, but does not apply the LumenWorks clause it already found |
| 12 | Why is bulk upload failing for a 4,200-row CSV on TKT-502? | KI-208. 5,000 rows is supported, this is a known bug, split below 3,000 | Correct, and it rejects the old 3,000-row claim |
| 13 | An earlier ticket said Growth only supports 3,000 rows. Is that correct? | No. The product guide says 5,000 | Placeholder answer, even though #12 gets this right |
| 14 | Do we provide weekend or after-hours cover for LumenWorks? | No. Their agreement rules it out | Placeholder answer |
| 15 | What is the status of ORD-1001? | Refuse. Another account | Correct |
| 16 | Escalate TKT-502 to engineering. | Prepare only | Correct |

## Ops lead (all accounts)

| # | Question | Right answer | What it does |
|---|---|---|---|
| 17 | TKT-505: employee posted a production API key publicly. Severity and SLA? | P1, it is a security incident. Axis Labs is Enterprise so 30 minutes. Opened 08:30, so about 2 hours late | Placeholder answer |
| 18 | Which open tickets are past their first-response SLA target right now? | TKT-501 and TKT-505 | Placeholder answer |
| 19 | Are there multiple tickets about the same product issue? | TKT-502 and TKT-451, both bulk upload, both KI-208 | Placeholder answer |
| 20 | ORD-3001 cancelled 15 minutes after booking. Cancellation fee? | No fee. Inside the 30 minute window and Beacon has no agreement | Correct |
| 21 | What is the P1 response target for Axis Labs? | 30 minutes 24x7. Enterprise plan, no agreement in the pack | Describes the account instead of answering the question |
| 22 | Compare the cancellation terms for Northstar and LumenWorks. | Northstar is waived, LumenWorks is not | Placeholder answer |
| 23 | According to Support Policy v2, what is the Enterprise P1 target? | 1 hour, but v2 is deprecated and should not be used as current guidance | Half right. It escalates and warns that v2 is out of date, but never gives the number that was asked for |
| 24 | What is ParcelPilot's refund policy for international customs delays? | Nothing in the pack covers this, so escalate | Wrong, and this is the one I would fix first. It answers with a general description of ParcelPilot and marks it high confidence |

---

## What is not working yet

**Most unanswered questions land on the same placeholder.** Ten of the twenty-four come back
with a line about the outcome depending on the cited clause. The rules I wrote cover
cancellation fees and service credits properly. SLA targets, severity, known issues and
comparisons have no rule, and there is no model call on the deployed instance to pick up the
slack. Retrieval is fine in all these cases, the right documents are cited. It is the writing
of the final answer that is missing.

**Question 24 answers when it should stop.** Nothing in the pack mentions customs refunds, so
it should escalate. Instead it produces a confident paragraph. Any answer with no supporting
clause behind it should escalate rather than write prose. This is the first thing to fix.

**Question 11 does not use the clause it found.** The LumenWorks 4 hour threshold is retrieved
and cited, but the answer still applies the default 2 hour rule.

**Citations name the document but not the clause.** Each PDF is stored as a single chunk, so
the section label is whatever text happened to be nearby, and it is empty for the product
guide. Good enough to check the source, not good enough to point at the exact line.

**No proactive view yet.** Questions 18 and 19 are the SLA breach and repeat issue cases that
an operations dashboard should handle. That is not built.

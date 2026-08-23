# Product Note

## Chosen broader problem

I focused on trust and reliability.

For support teams, a bot that answers quickly but cites the wrong policy is worse than a slower manual process. The product therefore makes source quality visible: answers show citations, confidence, and whether escalation is recommended.

## What the assistant handles

- Policy and SOP questions.
- Account/order/ticket lookups for authorised users.
- Multi-step questions that combine order data with policy or agreement text.
- Mock escalation creation with explicit confirmation.

## What I left out

- Real ticket-system write-back.
- Production authentication.
- A full proactive issue dashboard.
- Full semantic vector retrieval.
- Long-term conversation memory.

Those are useful, but the assessment's core risk is whether the system can answer safely over imperfect sources. I prioritised that first.

## What I would build next

1. Proactive support dashboard for SLA risk, recurring issues, and known-issue clusters.
2. Human correction workflow where reviewed answers become curated guidance.
3. Document freshness pipeline that automatically deprecates old policies.
4. Real ticket-system integration with audit logs.
5. Evaluation set that tracks answer verdict, citation quality, and escalation correctness.

## Success metric

The primary metric would be audited resolution rate: the percentage of support conversations resolved without human correction, measured alongside policy-error rate. Deflection alone is not enough because it can reward confident wrong answers.

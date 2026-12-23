# Open Decisions Summary

The full decision register is
[Feature 2 Owner Decisions](../3-decisions/02-owner-decisions.md). It contains
each question, a recommendation, and fields for the owner's answer and reason.
Recommendations are not decisions.

## Short open-items list

- Decide whether and how submitted searches are stored in conversation
  history, including ordering with search handoff.
- Approve the typed Feature 2-to-Feature 8 handoff contract.
- Inspect catalogue cuisine counts and approve the cuisine cutoff.
- Set request limits, retry/idempotency details, provider budgets, usage
  counters, and alerts.
- Decide whether unsent drafts survive reload and whether path switches clear
  cuisine state as well as text.
- Review Feature 2's short owner-answer list in
  `../3-decisions/02-owner-decisions.md`; F2-D01 is already resolved by
  Feature 1's account-required policy.
- Reuse the approved Feature 1 Gate 0 runtime. Production service targets are
  out of scope; demo request/provider-cost controls remain open.
- Resolve the explicitly deferred review findings in
  `../3-decisions/01-design-review.md`.

The design and remaining owner decisions must be approved before
implementation; Gate 0 runtime is already closed.

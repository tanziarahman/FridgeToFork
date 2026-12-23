# Open Decisions Summary

The owner asked for no questions, so every item below carries a planner
decision (recorded in [`../3-decisions/01-planner-decisions.md`](../3-decisions/01-planner-decisions.md))
rather than a pending owner answer.

## Decisions taken by the planner

- **F9-D01 Timing:** offline during data prep only; never during search or
  detail requests. Supersedes the older overview's first-need flow.
- **F9-D02 Vocabulary/ownership:** ESSENTIAL (=required/main) vs OPTIONAL;
  Feature 9 owns policy/contract, Feature 8 owns execution/storage.
- **F9-D03 Method:** LLM helper drafts labels per recipe in bounded batches;
  fake in tests, live wiring optional for the demo.
- **F9-D04 Confidence gate (owner-approved 2026-12-23):** ≥0.85 approved;
  0.60–0.84 pending review; <0.60 rejected. Only fully-approved recipes
  support confirmed matches.
- **F9-D05 Output validation:** every ingredient exactly once, enum roles,
  in-range confidence; one bounded retry, then review queue. No partial
  acceptance.
- **F9-D06 Versioning/cache:** labels bind to snapshot + classifier version;
  recipe-signature cache key reuses identical classifications across
  snapshots.
- **F9-D07 Batch controls:** dry-run count first, resumable/idempotent runs,
  key only in data-prep, ingredient data only — no worker container.
- **F9-D08 Review:** operator decisions via the data-prep report/command, no
  UI; partial-coverage snapshots may promote.

## Still dependent on other features

- Feature 1 Gate 0 runtime is approved and reused.
- Feature 8's snapshot/staging and canonical-ingredient contracts (Gate 1).
- Feature 4/7 confirmed-vs-uncertain consumption (Gate 2).

## Short open-items list

- Approve this design and the build plan; close the Feature 8/4/7 contracts.
- Freeze Gate 1 contract with Feature 8. Inspect the first report; change
  F9-D04 thresholds only with renewed owner approval.
- Implement slices in order; no production-readiness gate exists for this
  project.

No application code, tests, Docker configuration, dependencies, commits, or
pushes are authorized by this design draft.

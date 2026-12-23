# Feature 9 — Design Review

**Review date:** 2026-12-13  
**Scope:** Feature 9 discovery/design/decision documents as first drafted.  
**Reviewer:** Planner self-review (security, reliability, cost, simplicity
lenses) — the owner asked for no further question rounds and this project will
not go into production, so no external reviewer pass was run.  
**Disposition rule:** Fixed means the Feature 9 design now states the
correction; deferred items name the owning feature/decision.

## Summary

- **No Critical or High findings.**
- Findings below were fixed in the design except where explicitly deferred.

## Security reviewer (self-review)

1. **MEDIUM — Malformed model output could silently become catalogue truth.**  
   **Disposition — Fixed.** Strict output validation, one bounded retry, then
   review queue; no partial acceptance (F9-D05).

2. **MEDIUM — Classifier key or user data could leak into serving paths.**  
   **Disposition — Fixed.** Key only in data-prep environment; only dish name
   + ingredient names are sent; fakes in tests (F9-D07).

3. **LOW — Recipe text could act as prompt injection against the classifier.**  
   **Disposition — Partially fixed.** Input is canonical ingredient names from
   Feature 8 parsing (bounded inert data, not free recipe text), and output is
   validated against that exact input list. Residual demo risk accepted.

## Reliability reviewer (self-review)

1. **MEDIUM — Interrupted batches could duplicate provider calls or strand
   half-labelled recipes.**  
   **Disposition — Fixed.** Per-recipe writes, resumable runs that skip
   approved work, and cache-key deduplication.

2. **MEDIUM — Old overview flow classified at request time, contradicting
   Feature 4 F4-D05.**  
   **Disposition — Fixed.** F9-D01 makes offline-only classification explicit
   and names the superseded flow.

3. **LOW — Partial coverage at promotion could be invisible.**  
   **Disposition — Fixed.** Promotion requires the report to state
   approved/pending/rejected counts; uncertain recipes cannot be confirmed
   matches.

## Cost reviewer (self-review)

1. **MEDIUM — Full-catalogue LLM runs could be repeated per snapshot.**  
   **Disposition — Fixed.** Dry-run counts, recipe-signature cache reuse
   across snapshots, and skip-approved resume (F9-D06/F9-D07).

2. **LOW — A worker/queue would add infrastructure for a one-shot job.**  
   **Disposition — Fixed (avoided).** One-shot `data-prep` in the shared
   image; no worker container.

## Simplicity reviewer (self-review)

1. **MEDIUM — Three names (essential/required/main) for one distinction.**  
   **Disposition — Fixed.** Canonical ESSENTIAL/OPTIONAL with aliases noted
   (F9-D02).

2. **MEDIUM — Feature 9 overlapped Feature 8's classification execution.**  
   **Disposition — Fixed.** Feature 9 owns policy/contract; Feature 8 owns
   execution/storage; Features 4/7 only read.

3. **LOW — A review UI would be production overhead for a demo.**  
   **Disposition — Fixed (avoided).** Report + data-prep decision step only
   (F9-D08).

## Short open-items list

- Approve this design and build plan; reuse the already-approved Gate 0 runtime
  and close the Feature 8/4/7 contract gates.
- Freeze Gate 1 contract with Feature 8 (snapshot, canonical ingredients,
  report location); confirm Gate 2 consumption with Features 4/7.
- Eyeball the first real classification report and retune F9-D04 thresholds
  if the pending queue is unreasonable.

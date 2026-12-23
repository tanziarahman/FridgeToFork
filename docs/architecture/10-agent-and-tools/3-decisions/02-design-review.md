# Feature 10 — Design Review

**Review date:** 2026-12-15  
**Scope:** Feature 10 discovery/design/decision documents as first drafted.  
**Reviewer:** Planner self-review (security, reliability, cost, simplicity
lenses) — the owner asked for no further question rounds and this project will
not go into production, so no external reviewer pass was run.  
**Disposition rule:** Fixed means the Feature 10 design now states the
correction; deferred items name the owning feature/decision.

## Summary

- **No Critical or High findings.**
- Findings below were fixed in the design except where explicitly deferred.

## Security reviewer (self-review)

1. **MEDIUM — Recipe/web text could prompt-inject the model into wrong tools
   or invented links.**  
   **Disposition — Fixed.** Tool/web content is bounded untrusted data;
   intents are schema-validated; rendering uses tool fields structurally
   (F10-D03/F10-D05).

2. **MEDIUM — Model could be used to reach other conversations' data.**  
   **Disposition — Fixed.** Context is conversation-scoped and built by
   Feature 1; authorization comes from the verified envelope, never model
   output.

3. **LOW — Secrets could leak into prompts or logs.**  
   **Disposition — Fixed.** Keys stay server-side in the app environment;
   logs carry bounded outcome categories only.

## Reliability reviewer (self-review)

1. **MEDIUM — Stale results after a preference change could be narrated as
   current.**  
   **Disposition — Fixed.** Results bind to revision/generation; superseded
   results are discarded and prior results marked stale (Features 1/3 rules
   reused, not duplicated).

2. **MEDIUM — Tool failures could be phrased as empty successes.**  
   **Disposition — Fixed.** Shared error taxonomy; only `SUCCESS` carries
   data into phrasing (F10-D06).

3. **LOW — Ambiguous free-form input could dispatch a guessed search.**  
   **Disposition — Fixed.** Invalid/ambiguous intents clarify or fail
   validation without dispatch.

## Cost reviewer (self-review)

1. **MEDIUM — LLM parsing every typed submission would waste calls.**  
   **Disposition — Fixed.** Typed paths bypass the model (F10-D03); free-form
   turns are one parse + one phrasing at most.

2. **LOW — A separate agent service/framework would add runtime cost.**  
   **Disposition — Fixed (avoided).** Contract layer in the existing app; no
   new container (F10-D01).

## Simplicity reviewer (self-review)

1. **MEDIUM — Feature 10 could duplicate Feature 1's orchestration.**  
   **Disposition — Fixed.** Feature 10 owns contracts/rules only; Feature 1
   executes turns and owns the envelope.

2. **MEDIUM — Two superseded texts still describe request-time classification
   (overview; Feature 1 module list).**  
   **Disposition — Fixed in Feature 10.** F10-D08 names the supersession;
   those older documents were left untouched per scope and should be aligned
   when next edited.

3. **LOW — An eval/prompt-tuning program would be production overhead.**  
   **Disposition — Fixed (avoided).** Fake-first canned scenarios only
   (F10-D07).

## Short open-items list

- Approve this design and build plan; reuse the approved Gate 0 runtime and
  close the remaining tool/context contracts.
- Freeze Gate 1 tool contracts with Features 3–9; confirm Gate 2 context
  rules with Feature 1.
- Implement slices in order; no production-readiness gate exists.

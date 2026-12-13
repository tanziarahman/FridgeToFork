# Feature 7 — Design Review

**Review date:** 2026-12-13  
**Scope:** Feature 7 discovery/design/decision documents as first drafted.  
**Reviewer:** Planner self-review (security, reliability, cost, simplicity
lenses) — the owner asked for no further question rounds and this project will
not go into production, so no external reviewer pass was run.  
**Disposition rule:** Fixed means the Feature 7 design now states the
correction; deferred items name the owning feature/decision.

## Summary

- **No Critical or High findings.**
- Findings below were fixed in the design except where explicitly deferred.

## Security reviewer (self-review)

1. **MEDIUM — Client could swap recipe IDs to open another user's or wrong-source recipe.**  
   **Disposition — Fixed.** Only Feature 6's opaque selection handle crosses
   from the client; Feature 1 resolves it server-side and reauthorizes the
   conversation (`02-system-architecture.md`, `04-workflows.md`).

2. **MEDIUM — Invented or model-authored links/substitutes could mislead.**  
   **Disposition — Fixed.** Links and substitutes are tool-only with URL
   validation; the model never authors them (F7-D04/F7-D05).

3. **LOW — Remote images could hotlink unvalidated content.**  
   **Disposition — Fixed.** Validated references only, placeholder otherwise
   (F7-D06).

## Reliability reviewer (self-review)

1. **MEDIUM — Stale selections could open superseded or wrong-source details.**  
   **Disposition — Fixed.** Handles bind account/conversation/result set/
   source/snapshot/expiry and are rechecked at use; failures return to the
   preserved result list without opening anything.

2. **MEDIUM — Related-content failure could break the core recipe page.**  
   **Disposition — Fixed.** Learn more loads after the core detail and is
   omitted on any tool failure.

3. **LOW — Missing fields could render as 0 or blank-but-present values.**  
   **Disposition — Fixed.** Explicit Unavailable/omitted display rules in the
   domain model and failure table.

## Cost reviewer (self-review)

1. **LOW — Related-content providers could add recurring calls per view.**  
   **Disposition — Deferred as demo-optional.** Calls are capped (≤2 + ≤2),
   made once per view through Feature 1's existing tools, and faked in tests;
   live keys are optional wiring, not a design dependency (F7-D08).

2. **LOW — Building a detail cache/service would add infrastructure.**  
   **Disposition — Fixed (avoided).** Feature 7 stores nothing and adds no
   container, table, cache, or worker.

## Simplicity reviewer (self-review)

1. **MEDIUM — Feature 7 overlapped Feature 8's detail/read module.**  
   **Disposition — Fixed.** F7-D01 splits ownership: Feature 8 supplies the
   record, Feature 7 owns the page flow around it.

2. **LOW — You have/You need on dish searches would fabricate a comparison.**  
   **Disposition — Fixed.** Dish path shows a plain ingredient list (F7-D02).

## Short open-items list

- Approve this design and build plan; close the shared runtime gate (Gate 0).
- Freeze the Feature 6→7 selection and Feature 8 read contracts (Gate 1).
- Confirm Feature 8's nutrition-status vocabulary (Gate 2).

# Slice 4 — Feature 1/2/6 Search-Flow Integration

**Depends on:** Slices 1–3 and Feature 1/2/6 Gate 4.

## Behavior

Connect the typed ingredient request through Feature 1 to Feature 4, then return
the ranked candidate outcome to Feature 6. Preserve authenticated conversation
scope, preference revision, catalogue snapshot, idempotency, and search
generation. Feature 6 renders the supplied order and statuses without
recalculation.

Feature 4 supplies the candidate stream according to the agreed Feature 6
continuation contract; it does not mint client-trusted recipe IDs or selection
handles.

## Files

- Extend the Feature 1 orchestrator only at the agreed in-process boundary.
- Proposed integration tests: `tests/ingredient_search/test_search_flow.py`
- Feature 2 and Feature 6 files only where their owners approve a shared
  contract update.

## Tests — errors first

1. Missing/foreign conversation context does not reach catalogue search.
2. Stale preference revision or search generation cannot overwrite current
   results.
3. Retrying the same idempotency key does not repeat the logical search.
4. No-match, correction, stale, and unavailable outcomes stay distinct in the
   result state.
5. Feature 6 receives the same order, match class, missing items, and
   preference evidence Feature 4/8 returned.

## Done

- [ ] Feature 1/2/6 owners accept the typed boundary and status behavior.
- [ ] Docker unit/integration tests pass against fakes and the isolated test DB.
- [ ] Browser journey evidence is recorded in `5-results/`.
- [ ] No Feature 4-specific service, persistence, or provider is introduced.

# Slice 1 — Catalogue Query Contract

**Depends on:** Feature 1 runtime (already approved), Feature 8 Gate 1, Feature
3/8 preference contract (Gate 3).

## Behavior

Define the in-process request/result boundary from Feature 4 to Feature 8.
Feature 8 resolves raw ingredient names, validates cuisine and snapshot
context, applies its preference rules, and returns recognized/unrecognized
terms plus eligible recipe records, saved roles, provenance, and preference
evidence. Feature 4 does not duplicate that work.

## Files

- Contract/module: `src/fridge_to_fork/ingredient_search/contracts.py`
- Feature 4 adapter: `src/fridge_to_fork/ingredient_search/catalog.py`
- Tests: `tests/ingredient_search/test_catalog_contract.py`
- Coordinate any shared type with Feature 8; do not copy storage-row shapes
  into the consumer contract.

## Tests — errors first

1. Invalid or stale cuisine/snapshot reference returns a distinct stale/
   validation outcome.
2. Feature 8 unavailable is not returned as a successful empty catalogue.
3. Contract preserves recognized and unrecognized terms, role status,
   preference evidence, provenance, and snapshot version.
4. A valid request passes through to Feature 8 exactly once for one operation.

## Done

- [x] Feature 4's typed request/result shape and provider port are defined.
- [x] Feature 4 depends only on the contract, not Feature 8 storage details.
- [x] Tests use a fake Feature 8 adapter; no live provider calls.
- [ ] Feature 8 adopts the provider port before end-to-end integration.

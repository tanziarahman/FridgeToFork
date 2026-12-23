# Slice 4 — Feature 4 Catalogue Provider

**Risk:** High — stale or uncertain canonical/role data could make Feature 4
present an unsupported match.

**Depends on:** Slice 2, Gate 2, and Feature 4 Slice 1. The Feature 4 typed
contract is defined at
`src/fridge_to_fork/ingredient_search/contracts.py`; Feature 8 implements its
provider port.

## Behavior

Implement `Feature8CatalogPort.query_ingredient_candidates(query)` against
Feature 4's `IngredientCatalogQuery` and `CatalogResponse`.

The provider resolves raw ingredient names, validates cuisine/snapshot context,
applies strict preference eligibility, and returns snapshot-bound candidates,
recognized/unrecognized terms, role review states, preference evidence, and
provenance. A no-match reason distinguishes cuisine from strict-preference
exclusion; operational failure is `UNAVAILABLE`, not an empty success.

Role values are `ESSENTIAL`/`OPTIONAL`; review state is `approved`,
`pending_review`, or `rejected`. Only approved labels may support confirmed
matches. Pending, rejected, absent, or unclear roles remain uncertain. Feature
8 does not compare the user's list with recipe roles or rank ingredient fit;
Feature 4 owns those behaviors.

## Files it may touch

- `src/fridge_to_fork/recipe_data/ingredient_catalog.py` — provider for
  Feature 4's `Feature8CatalogPort`.
- `tests/recipe_data/test_ingredient_catalog.py` — provider and contract tests.
- Import the types from Feature 4's contract; do not duplicate them or expose
  persistence rows.

The package paths above are proposed for the approved Python layout. Any
contract change must be coordinated with Feature 4 before implementation.

## Tests — errors first

1. A selected cuisine without the same snapshot version returns a validation
   or stale outcome; the provider never silently uses a different snapshot.
2. Recognized canonical terms and unrecognized raw terms remain separate.
3. Missing, pending, or rejected role labels do not become approved.
4. Preference evidence, snapshot version, and provenance survive the response
   mapping unchanged.
5. A strict-preference miss and a cuisine no-match return distinct reasons.
6. Database/catalogue failure returns `UNAVAILABLE`, not `NO_MATCH`.
7. Feature 8 returns candidate records/roles but does not compute ingredient
   match status or ingredient-fit rank.

## Done checklist

- [ ] Gate 2 is approved by Features 8/9; only approved role labels support
  confirmed matching.
- [ ] Provider responses validate as the Feature 4 `CatalogResponse`.
- [ ] Canonical resolution, unknown terms, cuisine, preference evidence, and
  snapshot status are explicit.
- [ ] Feature 4 remains the only owner of ingredient comparison and ranking.
- [ ] No ingredient-search UI, duplicate ranker, or new service is added.


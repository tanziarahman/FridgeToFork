# Testing Strategy

## Unit tests

- Empty, whitespace-only, repeated-comma, and malformed ingredient input.
- Some unknown ingredients continue with recognized terms; all unknown terms
  produce a correction outcome.
- Essential ingredients determine full/partial status; optional ingredients
  are neither required nor missing.
- Full matches precede partial matches; partial ordering follows the
  owner-confirmed missing-count and matched-input rules.
- Uncertain role assignments never become confirmed matches.
- Stable ordering for otherwise tied candidates, once its tie-breaker is
  approved.

## Boundary and integration tests

- Feature 8 returns canonical recognized/unrecognized terms, role data,
  cuisine/snapshot validity, and preference evidence in the shared contract.
- A stale cuisine/snapshot is rejected and does not silently query the new
  snapshot.
- Feature 8 strict preference filtering and evidence values are preserved.
  Feature 4 may use eligible soft-goal evidence only after primary ingredient-
  fit ranking and never recalculates the evidence.
- A cuisine no-match requests confirmation; declining keeps the original
  cuisine.
- A preference-only no-match uses Feature 3's relaxation path and never
  triggers web fallback.
- Catalogue/database failure is distinct from a successful no-match.
- Search retries and stale generations do not duplicate or overwrite current
  results.

## Docker and browser verification

Reuse Feature 1's shared test profile and isolated test database. Use fakes for
Feature 8, Feature 1, and Feature 6 contracts; do not call live providers.

Planned journey: submit a mixed recognized/unrecognized ingredient list, see
full and partial local matches with accurate missing-essential details, decline
a cuisine broadening offer without changing the filter, and verify uncertain
role candidates remain separate. Record Docker and browser evidence in
`5-results/` after implementation.

No tests are created by this planning document.

# Workflow

## Ingredient search

1. Feature 1 verifies the signed-in user and active conversation, then sends
   the typed ingredient request with the current preference revision and
   search generation.
2. Feature 8 resolves ingredient terms, validates cuisine/snapshot context,
   applies strict preference filters, and returns eligible local recipe records
   with saved roles, preference evidence, and any eligible soft-goal evidence.
3. If no submitted ingredient is recognized, Feature 4 returns a correction
   outcome. If only some are recognized, it continues with those and carries
   the unrecognized terms into the response.
4. Feature 4 compares recognized terms with each recipe's essential/optional
   roles. Full matches rank first. Partial matches rank by fewer missing
   essential ingredients, then by more of the user's ingredients matched.
   Eligible soft-goal evidence may affect ordering only after these ingredient-
   fit criteria; Feature 4 does not recalculate preference evidence.
5. Recipes with uncertain roles are kept separate from confirmed candidates.
6. Feature 4 returns candidates and a typed outcome through Feature 1 to
   Feature 6. Feature 6 renders the supplied order/status; Feature 7 may use
   the originating ingredient context after a result is selected.

## No-match handling

- If cuisine is the reason no recipe candidates remain, return a
  cuisine-broadening offer. Do not broaden until the user accepts. On decline,
  keep the current cuisine and allow the user to edit the search.
- If Feature 8 reports that strict preferences exclude all candidates, let
  Feature 3 handle its explicit relaxation flow. Do not present this as a
  cuisine miss and do not call Feature 5's web provider.
- If a catalogue or database operation failed, report it as unavailable rather
  than returning a successful empty result.

## Failure handling

Invalid input, stale cuisine/snapshot, no recognized ingredients, no matches,
uncertain roles, and unavailable dependencies remain distinguishable. Retries
of a submitted search reuse Feature 1's idempotency/search-generation
mechanism; a superseded response is not displayed as current.

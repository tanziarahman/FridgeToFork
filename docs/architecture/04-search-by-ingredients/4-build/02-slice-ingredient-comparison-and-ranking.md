# Slice 2 — Ingredient Comparison and Ranking

**Status:** Implemented test-first. Depends on Slice 1 and the owner-approved
Feature 9 role thresholds; Feature 8 must provide these states in its provider.

## Behavior

Compare recognized user ingredients with each eligible recipe's saved roles.
An approved recipe is a full match when all essential ingredients are present;
otherwise a recipe with at least one essential ingredient present is partial.
Optional ingredients are never required or listed as missing. If any role is
unapproved or unclear, a candidate with recognized overlap is assigned to
`OTHER_POSSIBILITIES`; it is not presented as a confirmed match. A record with
no essential roles is not an ingredient match.

Rank full matches first, then partial matches by fewer missing essential
ingredients and more of the user's ingredients matched. Use ascending
`source_srno` as the final stable tie-break. Soft-goal ordering is deferred
until Feature 8 provides the comparable evidence agreed under F3-D18.

## Files

- Matcher/ranker: `src/fridge_to_fork/ingredient_search/matching.py`
- Tests: `tests/ingredient_search/test_matching.py`

## Tests — errors first

1. Missing or unknown role state cannot produce a confirmed match.
2. Optional-only overlap does not satisfy a required ingredient.
3. Full matches rank ahead of partial matches.
4. Partial ranking follows missing-required count, then matched-user count.
5. Missing details contain essential ingredients only.
6. Ingredient comparison is case-insensitive on canonical names.
7. Recipes with no essential roles do not become confirmed matches.
8. Ties use ascending stable `source_srno`.

## Done

- [x] Only Feature 4 computes ingredient-fit status and order.
- [x] Feature 8 preference evidence remains unchanged on every candidate.
- [x] Feature 6 reliability/display mapping is respected.
- [x] Focused and full Docker tests pass.
- [ ] Feature 8 provider returns the agreed role states before integration.

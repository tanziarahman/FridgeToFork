# Slice 3 — Unknown Input and No-Match Outcomes

**Status:** Implemented test-first. Depends on Slices 1–2 and the Feature 2/3/8
no-match contract; longer-term database integration remains in Slice 4.

## Behavior

- If no user ingredient is recognized, return a correction outcome and do not
  report “no recipes found.”
- If some are recognized, continue using those and return the unknown raw
  terms for display.
- If cuisine yields no candidates, offer broadening without changing the
  current search until the user confirms.
- If strict preferences yield no candidates, return the preference outcome for
  Feature 3's user-approved relaxation flow. Do not broaden cuisine as a
  substitute and do not trigger web fallback.
- Keep uncertain-role candidates separate from reliable full/partial matches.

## Files

- Outcome mapping: `src/fridge_to_fork/ingredient_search/outcomes.py`
- Tests: `tests/ingredient_search/test_outcomes.py`

## Tests — errors first

1. No recognized terms yields correction, not successful no-match.
2. Mixed recognized/unknown input searches recognized terms and retains unknowns.
3. Cuisine no-match does not broaden until explicit confirmation.
4. Strict-preference no-match remains distinct and does not invoke web search.
5. Database/catalogue failure is unavailable, not no-match.
6. Uncertain roles do not inflate the reliable result count.
7. Stale cuisine or snapshot requests a catalogue refresh without altering input.

## Done

- [x] Feature 2 and Feature 3 can distinguish the action required from the
  status code/reason through `IngredientSearchAction`.
- [x] The original cuisine and input remain available when the user declines
  broadening; this module does not mutate the request.
- [x] Focused and full Docker tests pass.
- [x] Preference-only misses never trigger web fallback (no web path exists).
- [ ] Feature 1/2/6 integration wires these actions to user-facing flows in Slice 4.

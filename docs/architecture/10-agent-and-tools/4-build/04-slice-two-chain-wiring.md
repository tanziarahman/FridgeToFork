# Slice 4 — Two-Chain Wiring to Real Tools

**Risk:** Medium-high — integration drift between the registry contracts and
each owning feature's behaviour.

**Depends on:** Slice 3 and Gates 1–2.

## Behavior

Replace fakes with adapters delegating to the owning features: ingredient
chain (`find_by_ingredients` → labels/compare → `get_recipe` → optional
substitute/articles/videos) and dish chain (`find_by_dish` → only genuine
local miss → `find_recipe_web` → detail flow). Preference changes persist
via Feature 3 and rerun the active chain under the new revision; stale
results are discarded. `get_essential_optional` reads saved labels and makes
no classifier call.

## Files it may touch

- Feature 10 adapters mapping registry contracts to Features 3–9 boundaries.
- Feature 1 orchestrator wiring only as needed for dispatch/rendering.
- Contract/integration tests against real (test-database) feature modules;
  fakes remain for model/provider boundaries.

No new behaviour inside owning features beyond exposing their agreed
contracts; no direct DB/provider access from the registry.

## Tests — errors first

1. Preference-only no-match triggers zero web calls.
2. Genuine local dish miss triggers exactly one admitted `find_recipe_web`
   path; local hit triggers none.
3. Search/detail requests make zero classifier calls (Feature 9 fake count).
4. Late response for a superseded preference revision is discarded.
5. Both chains complete end-to-end on test data: results → detail →
   comparison/substitute/related sections as available.
6. Owning-feature failures surface as their mapped taxonomy statuses, not
   empty successes.

## Done checklist

- [ ] All nine tools implemented behind contracts by their owners.
- [ ] Chain sequences match the design; fallback trigger verified by tests.
- [ ] Preference rerun and stale-discard verified end-to-end.
- [ ] Focused and full Docker tests pass.

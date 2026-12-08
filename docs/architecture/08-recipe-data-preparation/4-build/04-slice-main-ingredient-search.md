# Slice 4 — Main-Ingredient Search

**Risk:** High — ingredient normalization and main/optional classification
determine whether recommendations actually use what the user has.

**Depends on:** Slice 2 and Gate 2. Can run in parallel with Slice 3 after
Slice 2 freezes the shared recipe-candidate contract; keep search modules and
UI components in disjoint files.

## Behavior

A user lists available ingredients. The app canonicalizes them using
approved aliases and finds recipes where all listed ingredients are
classified as main ingredients. Those full matches rank first. If there are
too few, the app may show labeled partial matches and identify which requested
ingredients are used, missing, or only optional. Ingredient roles are
classified once per recipe/version and saved; uncertain classifications are
not treated as confirmed main ingredients.

## Files it may touch

- One-time ingredient-role classifier/review module under
  `src/recipe_data/ingredient_roles/`.
- Role persistence migration/repository under the selected data layout.
- Ingredient normalization/alias module under
  `src/catalog/ingredient-normalization/`.
- Ingredient-search query and result assembler under
  `src/catalog/ingredient-search/`.
- Separate ingredient-search UI component/route.
- Unit, catalog-integration, and browser tests under
  `tests/catalog/ingredient-search/` and `tests/recipe_data/ingredient_roles/`.

Exact physical filenames/extensions follow Gate 0. This slice must not change
the shared candidate contract without coordination with Slice 3.

## Tests — errors first

1. Empty input, malformed ingredient tokens, and unsupported/ambiguous aliases
   return a clarification or safe no-match result.
2. A recipe with an uncertain main/optional classification is not treated as
   a confirmed full main-ingredient match.
3. If no full matches exist, partial matches are explicitly labeled and show
   which requested main ingredients are not covered.
4. An ingredient classified only as optional does not satisfy a main-
   ingredient constraint.
5. A user input whose normalized ingredients all match a recipe's approved
   main roles returns that recipe ahead of partial matches.

## Done checklist

- [ ] Gate 2 is recorded.
- [ ] Classification is stored once per recipe/version with method,
  confidence, and review state.
- [ ] Uncertain labels do not silently become main-ingredient matches.
- [ ] Alias normalization retains the raw user/source terms for explanation.
- [ ] Results distinguish full matches from partial matches.
- [ ] This slice touches no dish-search files owned by Slice 3 unless the
  shared interface change is reviewed.


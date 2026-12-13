# Slice 3 — Ingredient Comparison and Substitutions

**Risk:** Medium — comparison mistakes would tell users they lack (or have)
ingredients they do not.

**Depends on:** Slice 2 and Gate 3.

## Behavior

For ingredient-search selections, the detail page splits ingredients into
**You have** (matched against the bound user-ingredient context) and
**You need** (missing required/main ingredients only). Optional ingredients
stay in the full list marked Optional and never enter **You need**. Tapping a
needed ingredient asks the `suggest_substitute` tool for curated substitutes
and shows them, or "No substitution available". Dish-path details are
unchanged (plain ingredient list, no substitution action).

## Files it may touch

- Feature 7 comparison logic and You have / You need view sections.
- Feature 1/4 binding of recognized user ingredients to the selection.
- `suggest_substitute` tool and its curated substitution data (Feature 8 data
  boundary).
- Unit/component tests for the split and lookup.

## Tests — errors first

1. Unrecognized/foreign ingredient context cannot leak into another
   conversation's detail.
2. A missing optional ingredient never appears in **You need** and gets no
   substitute action.
3. Duplicate/alias ingredient names compare by canonical identity, not raw
   text.
4. Tool failure or empty table for an ingredient shows "No substitution
   available", never an invented suggestion.
5. Ingredient-path detail shows correct have/need with quantities; dish-path
   detail still shows a plain list.

## Done checklist

- [ ] Gate 3 recorded; substitution table present (small curated set is fine).
- [ ] Comparison uses Feature 8 canonical/required-optional data only.
- [ ] Substitutes are tool-backed and on-demand per ingredient.
- [ ] Focused and full Docker tests pass.

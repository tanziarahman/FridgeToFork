# Slice 2 — Local Recipe Detail

**Risk:** Medium — first user-visible detail page; wrong-record or
false-precision display would mislead cooks.

**Depends on:** Slice 1 and Gates 1–2.

## Behavior

Selecting a local result card resolves its handle (Feature 1), loads that
recipe's record from Feature 8's read model within the pinned snapshot, and
shows Screen 4's core: name, prep/cook times, servings, calories, the full
ingredient list with quantities where available, numbered steps, and
per-serving calories/protein/carbohydrates/fat — each nutrition value with
its Feature 8 status. Missing values read Unavailable, never 0. An image
shows only from a validated reference, else a placeholder. A stale or foreign
selection opens nothing and returns to the preserved results.

## Files it may touch

Logical boundaries, exact paths frozen at Gate 0:

- Feature 1 route/orchestrator: selection-handle resolution and authorization.
- Feature 7 detail flow and detail view components.
- Feature 8 read model (owned by Feature 8) only if the agreed record shape
  is missing.
- Unit/component/contract tests; browser journey for local selection.

No comparison, substitutions, web details, or related content in this slice.

## Tests — errors first

1. Foreign-account/conversation or stale/expired handle opens nothing.
2. Source/snapshot mismatch fails safely; card text is never used as detail
   data.
3. Missing nutrition/times/servings render Unavailable, not 0 or blanks
   presented as values; estimated values stay labelled estimated.
4. Database failure is a bounded error, not an empty recipe.
5. A valid local selection shows exactly its own record: summary, ingredients
   with quantities, ordered steps, nutrition statuses, image or placeholder.

## Done checklist

- [ ] Gates 1–2 recorded; selection and read contracts frozen with
  Features 6/8.
- [ ] Feature 7 adds no storage, service, or provider.
- [ ] Return-to-results preserves the Feature 6 list state.
- [ ] Focused and full Docker tests pass.

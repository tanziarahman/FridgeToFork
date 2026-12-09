# Slice 2 — Path Choice and Entry Forms

## Goal

Let a signed-in user choose one of the two paths, confirm it, and enter the
matching kind of input without accidentally submitting an empty or mismatched
request.

## Behavior

- Show **I have ingredients** and **I want a specific recipe** as two choices
  within one Recipe Agent.
- Require a selection before **Confirm**; after confirmation show the matching
  form.
- Recipe path accepts a recipe name only, not a general cooking question.
- Ingredients path accepts one text field containing comma-separated
  ingredient names; quantities are not required.
- A separate **Search** action remains disabled until the relevant field has
  at least one non-whitespace value. Submission is implemented in Slice 4.
- **Back** returns to path choice before submission. Switching paths clears
  path-specific text. Clearing cuisine state too follows F2-D16.

## Files it may touch

Logical boundaries, with exact names/extensions frozen at Gate 0:

- `src/ui/search-start/` — path selection, confirmation, forms, and local state.
- `src/application/` — only the existing Feature 1 route/interface needed to
  serve this UI; do not add a competing orchestrator.
- `tests/ui/search-start/` — component/state tests.
- `tests/application/` — only if the shared request validator is introduced in
  this slice.

Do not modify Feature 8 matching modules or add an agent/service.

## Tests — errors first

1. Confirm with no selected path is blocked and gives a clear prompt.
2. Whitespace-only recipe name or ingredient list keeps Search disabled.
3. A recipe form cannot include cuisine or ingredient-list fields.
4. An ingredient form cannot include a recipe-name field; comma parsing trims
   whitespace and ignores empty tokens.
5. Going Back and switching paths clears path-specific text. If F2-D16 is
   approved, also verify cuisine is cleared when leaving Ingredients.
6. Reloading an unsent form follows the owner-approved F2-D13 behavior.
7. Valid recipe-name and ingredient entries render their expected forms, and
   Search becomes available only for valid input.

## Done checklist

- [ ] Path selection and confirmation are reachable from the existing Recipe
  Agent UI.
- [ ] Each path displays only its own form.
- [ ] Invalid/empty values are blocked in the UI and rejected at the
  application boundary.
- [ ] Back/switch behavior matches the owner-approved reset decision.
- [ ] Reload behavior matches the owner-approved draft-retention decision.
- [ ] Focused component/validation tests pass in Docker.
- [ ] No matching, ranking, preferences, or result presentation is added.

## Open items before execution

- Close Gate 1: approve form labels/accessibility and answer F2-D13/F2-D16.
- Confirm the Feature 2 design and shared stack before implementation.

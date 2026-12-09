# Testing Strategy

Testing is planned only. No application language, test runner, command, or
Docker configuration is selected.

## Unit tests

- Parse the selected path and enforce the mutually exclusive path fields.
- Trim recipe names and split ingredient input on commas.
- Handle whitespace-only input, repeated commas, empty tokens, and at least one
  usable ingredient.
- Allow cuisine only on the ingredient path; map **Any** to no cuisine
  restriction.
- Reject unsupported path values and malformed requests.
- Require and reuse the idempotency key across retries; keep correlation IDs
  separate.
- Bind a selected cuisine to the version that supplied the option and handle a
  stale version without silently changing the filter.
- Clear path-specific text when switching paths.
- Verify loading/duplicate-submit state and retry-state transitions.

## Contract and integration tests

- UI/application request shape agrees on the path-specific fields,
  cuisine-catalogue version, idempotency key, and error response; trusted session
  and conversation context are supplied separately.
- Server-side validation rejects client-bypassed empty or mismatched fields.
- Feature 8's catalogue boundary is authoritative for supported-cuisine
  options and server-side validation.
- A selected cuisine option list and submitted cuisine are bound to a catalogue
  snapshot; promotion between load and submit produces a stale-option response.
- Every recipe-search request requires a valid signed-in session and uses
  trusted identity; a submitted owner ID is never trusted.
- The Feature 1 orchestrator dispatches the correct typed request to the selected Feature 8
  search module and does not call an LLM to infer the path.
- Conversation persistence follows the approved access/history policy and
  reports storage failure accurately.
- Timeout/retry and idempotency behavior do not create duplicate submitted
  turns or repeat dispatch for the same key.
- If provider-backed search is enabled, request limits, call caps, redacted
  usage counters, and budget alerts are verified at the owning feature
  boundary. Per-account and global limits must be tested server-side.
- Use a fake search module and isolated test database; routine tests make no
  external identity, LLM, web, or nutrition-provider calls.

## Component tests

- Path-selection screen requires selection and confirmation before showing the
  corresponding form.
- Back navigation allows path changes before search; switching paths clears
  the complete path-specific draft, including cuisine when leaving Ingredients
  (pending owner confirmation).
- Recipe form shows only the recipe-name field.
- Ingredient form shows the ingredient field and optional cuisine selector;
  recipe form never shows cuisine.
- Search is disabled for empty/whitespace input and enabled for valid input.
- Progress state prevents duplicate submissions.
- On a failed request, values remain available and retry is possible.
- Error messages are actionable and do not expose internal details.

## Browser end-to-end tests in Docker

1. Select Recipe name, confirm, enter a name, and submit the structured request.
2. Select Ingredients, confirm, enter comma-separated names, optionally choose
   one cuisine, and submit.
3. Confirm **Any** is the default and cuisine is unavailable on the recipe path.
4. Go back, switch paths, and verify path-specific text is cleared.
5. Try empty/whitespace-only inputs and verify submission is blocked.
6. Simulate a slow response and verify progress and duplicate-click prevention.
7. Simulate a failed handoff and verify the input remains and retry works.
8. Test missing/expired session behavior and ensure another user's conversation
   cannot be accessed.
9. Load cuisine options, simulate catalogue promotion, submit the old selected
   cuisine, and verify refresh/retry without loss of ingredient text.
10. Simulate a lost response after server completion and verify retry with the
    same idempotency key does not duplicate work.

## Highest-priority error cases

1. Empty or malformed request reaches the server despite client validation.
2. Search handoff fails but the UI incorrectly displays success/no results.
3. Expired identity or wrong conversation ownership exposes private history.
4. Database/persistence failure is hidden or creates a false successful turn.
5. Timeout followed by retry duplicates a user turn or request.
6. Invalid cuisine or a cuisine supplied for the recipe path is accepted.

Focused tests, full tests, browser journeys, and clean Docker rebuilds must run
inside the approved container workflow. Exact commands are set after the stack
is chosen.

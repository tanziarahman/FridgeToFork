# Slice 4 — Submit and Hand Off Search

## Goal

Submit the validated path-specific request through Feature 1's existing
orchestrator to the correct Feature 8 search module, with safe authorization,
deduplication, persistence, and retry behavior.

## Behavior

- Require a valid signed-in session and resolve/create the active conversation
  only within that account.
- Apply approved input ceilings, per-account rate/concurrency limits, and the
  global capacity guard before dispatch.
- Send a typed recipe-name or ingredient request. Keep trusted session and
  conversation context outside the user-entered request fields.
- Require a stable idempotency key scoped to account, conversation, and
  operation; retries reuse the key. Correlation IDs remain separate.
- Persist the submitted turn before dispatch only if the owner approves F2-D02.
  If approved, a failed dispatch leaves a retryable turn without duplicating it.
- Show progress before sending, prevent duplicate in-flight submissions, and
  clear progress on a terminal response.
- On validation/auth/handoff failure, show a bounded error, retain input, and
  let the user retry safely. Never represent a failure as “no matches.”
- After the terminal outcome, provide the owner-approved way to start another
  search (F2-D03).
- Matching, result rendering, and web fallback remain in their owning later
  features.

## Files it may touch

Logical boundaries, with exact names/extensions frozen at Gate 0:

- `src/ui/search-start/` — Search action, busy/error/retry states.
- Feature 1's existing application orchestrator and conversation boundary —
  only the typed request integration, auth enforcement, persistence decision,
  idempotency, and dispatch. Do not create a Feature 2 handler/service.
- Feature 8's search-module interface only as required to align the typed
  request and terminal outcome contract. Do not duplicate search logic.
- Existing conversation persistence/schema only if approved by F2-D02 and
  Feature 1 owners; no new search table by default.
- `tests/ui/search-start/`, `tests/application/`, and
  `tests/integration/` — focused tests at the established stack boundaries.

## Tests — errors first

1. Missing/expired identity or a foreign conversation cannot dispatch or read
   another user's data.
2. Over-limit input, invalid path fields, unsupported cuisine, or stale
   catalogue version is rejected before persistence/dispatch.
3. Search-module failure is not displayed as success or as an empty result.
4. Persistence fails before dispatch: do not dispatch or report success when
   persistence is required.
5. Dispatch fails after the recommended persist-before-dispatch step: preserve
   the turn, report failure, and retry with the same key without adding a
   duplicate turn.
6. Lost response after server completion: retry with the same idempotency key
   returns/reconciles the existing operation and does not dispatch duplicate
   work.
7. Repeated direct requests exceed per-account/global limits server-side.
8. Slow response shows progress immediately and prevents a second in-flight
   submit; terminal success clears progress.
9. Valid recipe and ingredient requests reach only their corresponding Feature
   8 path; `Any` omits the cuisine restriction.

## Done checklist

- [ ] F2-D02, F2-D03, F2-D05, and F2-D08 are answered; transaction ordering,
  new-search behavior, and terminal/pending outcome semantics are frozen.
- [ ] F2-D07 and F2-D14 limits are approved and enforced server-side.
- [ ] Feature 1 remains the only owner of auth, orchestration, and conversation
  writes.
- [ ] Feature 8 remains the owner of catalogue matching and cuisine validation.
- [ ] Idempotency prevents duplicate persisted turns and handoffs on retry.
- [ ] Required redacted usage counters are present; provider-backed work stays
  disabled until F2-D14/F2-D15 budgets and alerts are approved.
- [ ] Focused, contract, integration, and browser tests pass in Docker.
- [ ] Full Docker suite, clean rebuild, and planned browser journeys pass; save
  evidence under `5-results/`.

## Open items before execution

- Close Gates 3–4: answer F2-D02/F2-D03/F2-D05/F2-D07/F2-D08/F2-D14/F2-D15.
- Agree conversation persistence/ordering, terminal outcome semantics, retry
  storage, limits, and budget controls with Feature 1 and Feature 8.
- Confirm the Feature 2 design and plan are approved before implementation.

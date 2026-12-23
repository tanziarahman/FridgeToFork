# Reliability and Scalability

## Reliability behavior

- Keep unsent form state in the UI. A failed submission returns the user to a
  retryable state without clearing their entered values.
- Show progress immediately before sending a submission, disable Search while it
  is pending, and clear the busy state only after a terminal response.
- Validate before dispatch. Invalid requests must not be stored or sent to the
  recipe-search module.
- A transient application/network failure must be visible and must not be
  represented as “no recipes found.”
- Require a valid signed-in session, as specified in Feature 1; expired/invalid
  sessions are authentication failures, not search results.
- If conversation persistence is required, do not acknowledge completion unless
  the required write and handoff have reached the agreed success point.

## Duplicate and retry behavior

- The UI prevents concurrent duplicate clicks.
- Every submit action has a stable idempotency key, reused after timeouts. The
  server checks it before dispatch and returns/reconciles the existing operation
  rather than creating duplicate work. Correlation IDs are separate.
- Scope idempotency by verified account, conversation, and operation. A duplicate
  with the same key returns the existing outcome or an in-progress state; it
  does not dispatch a second operation.
- Define bounded request/orchestrator timeouts and terminal versus pending
  status semantics with the Feature 8 contract. A timeout must not be interpreted
  as proof that the server did not act.
- Do not add a durable job queue for this feature by default. Feature 2 submits
  to in-process application modules and introduces no background work.

## Scalability

- Keep Feature 2 stateless between requests apart from existing conversation
  storage; unsent drafts are not stored server-side.
- Reuse Feature 1's shared application and database boundaries. Do not create a
  separate search service, database, cache, or worker.
- Bound input size, request rate, and query duration after product/runtime
  targets are approved.
- Before provider-backed search is enabled, require per-account rate/concurrency
  controls, per-request provider-call/time caps, and shared budget/alert rules
  with the feature that owns those providers.
- Emit redacted counters for submissions, retries, deduplicated requests, and
  downstream provider usage; never log user-entered recipe/ingredient text for
  cost attribution.
- Production latency, availability, and concurrent-user targets are out of
  scope for this demo. Keep request-rate and provider-cost controls under the
  approved request-budget decisions.

## Failure recovery

| Failure | Expected behavior |
|---|---|
| UI/network timeout | Retain form values, clear busy state, offer retry |
| Application unavailable | Show a retryable service error; do not imply no match |
| Required identity service unavailable | Fail closed for protected search; do not expose conversation data |
| Shared database unavailable | Fail operations requiring it; do not claim persistence |
| Recipe module unavailable | Report handoff failure; do not return a fabricated empty result |
| Cuisine data unavailable | Keep **Any** usable if supported by the search contract; otherwise return a clear service error |
| Selected cuisine list is stale after snapshot promotion | Reject the specific cuisine as stale, refresh options, and retain the ingredient text |

Draft recovery across a full page reload is an owner decision. The transaction
boundary between persistence and search handoff remains deferred until the
conversation-persistence decision is made. Neither decision may weaken the
required idempotency behavior. Before any provider-backed path is enabled,
approve input ceilings, per-account/global request controls, provider-call
budgets, usage measurement, and alerts.

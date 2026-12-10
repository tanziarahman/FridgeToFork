# Reliability and Scalability

## Search behavior

- Always attempt the local catalogue before invoking a web provider.
- Trigger web fallback only when no local candidate passes the approved
  plausible-match threshold.
- Use bounded timeouts for local database, web search, page extraction, and
  validation boundaries.
- Apply one end-to-end request deadline across local lookup, cache lookup, web
  search, extraction, validation, and local fallback. Pass the remaining
  deadline to each stage and reserve time for recovery; numeric duration is
  settled with project service targets.
- Treat provider failure, database failure, invalid extraction, and “no
  reliable recipe found” as distinct outcomes.
- Treat provider zero-results, provider failure, and ambiguous completion as
  distinct states. Only zero-results/failure proceed to the common no-usable-web
  recovery; ambiguous completion stays pending until reconciled.
- If web fallback fails, retain eligible local near-misses and/or similar
  catalogue dishes according to the Feature 8/6 outcome contract.

## Retry and idempotency

- Reuse Feature 1's request/idempotency mechanism for retries; a timeout must
  not silently create duplicate conversation turns or repeated billable web
  work.
- Retry only transient network/server/rate-limit failures, with bounded
  attempts/backoff and the same idempotency identity.
- Every initial call and retry shares the same provider-wide quota/concurrency
  and cost controls; do not grant retries a fresh budget.
- Use Feature 1's durable operation/idempotency status for the request. Pass a
  provider idempotency key when supported; when provider completion is
  ambiguous, reconcile or keep the operation pending/unknown rather than
  blindly dispatching a second billable call.
- Use an idempotent cache-write key in Feature 8. If a write response is
  ambiguous, reconcile with that key before claiming the recipe was cached,
  returning it as transient-only, or retrying the write.
- Do not retry malformed extraction, denied source permission, invalid input,
  or permanent provider configuration errors as if transient.
- The exact terminal/pending outcome semantics follow Feature 1's typed
  request contract and remain open.
- A provider timeout with an ambiguous completion must not trigger a blind
  duplicate call. Reconcile through Feature 1's durable operation/status
  mechanism where available; otherwise surface an explicit pending/unknown
  outcome until the owning contract defines safe retry behavior.

## Degradation

| Failure | Expected behavior |
|---|---|
| Local database/catalogue unavailable | Show search unavailable; do not invoke web as a substitute for an unavailable local system unless the owner explicitly approves that policy |
| No plausible local match | Invoke web fallback within the approved per-request budget |
| Cache hit | Return the fresh permitted candidate without a provider call |
| Provider-wide quota/cost exhausted | Do not call provider; return local near-misses/similar dishes or a bounded provider-unavailable outcome |
| Web provider timeout/rate limit | Preserve a distinct provider-failure status, then use common local recovery |
| Web provider returns zero results | Preserve a distinct no-web-results status, then use the same common local recovery |
| Extraction incomplete/invalid | Reject as a usable recipe; use local suggestions only |
| Cache write timeout/unknown commit | Reconcile by the same idempotency key before retrying or claiming cache status |
| End-to-end request deadline exceeded | Stop remaining stages and return a typed timeout/pending outcome, not “no match” |
| Identity/conversation failure | Fail closed; do not reveal account or conversation data |

## Scalability and cost

- Reuse the existing application and database deployment; do not add a
  Feature 5 service, queue, worker, cache, or database.
- Keep web requests bounded by page/result count, content size, time, and
  provider budget.
- Coordinate provider-wide quota, concurrency, and total cost caps across app
  instances, accounts, concurrent requests, and retries. Fail closed when the
  shared cap is exhausted.
- Coalesce concurrent identical cache misses into one web request where the
  existing Feature 1/8 operation boundary supports single-flight behavior.
- Emit redacted per-operation provider usage (provider, operation, billed
  units, pricing version, outcome); define thresholds and stop/degrade alerts
  after provider selection.
- Record redacted metrics for local plausible/no-match outcomes, web fallback
  attempts, validation failures, cache-permission outcomes, retries, and
  provider usage.
- Do not log user-entered dish names or full extracted pages for cost
  attribution.
- Set throughput, latency, availability, and budget targets after provider and
  workload choices are approved.

## Open items at this planning checkpoint

- Local-match threshold and provider contract remain open.
- Timeout, retry, idempotency, and terminal outcome semantics must align with
  Feature 1/8 before implementation.
- Cache behavior must follow documented source permission and retention rules.

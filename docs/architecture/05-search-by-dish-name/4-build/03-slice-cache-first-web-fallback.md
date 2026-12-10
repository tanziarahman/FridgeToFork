# Slice 3 — Cache-First Web Fallback

## Goal

When local search returns no plausible candidate, check permitted cached
recipes first, then make one bounded, budget-admitted web search/extraction
attempt and validate its result.

## Behavior

- A plausible local candidate never triggers web search.
- After a local miss, Feature 8 checks for a fresh, permission-approved cached
  candidate before any provider call.
- On cache miss, Feature 1 provider admission control checks the shared
  provider-wide quota/concurrency/spend budget and single-flight status.
- Only an admitted cache miss invokes the existing Feature 1 web tools.
- Reject incomplete, oversized, unsafe, or low-quality extraction. Required
  fields include source URL, ingredients, quantities, and instructions.
- A web recipe is tagged **From the web**. Cache only when source permission
  and the stricter cache-quality gate pass. Return transiently only when both
  display permission and display-quality checks pass.
- Use Feature 1's idempotency/operation-status envelope. Ambiguous provider
  completion remains pending/unknown; do not blindly repeat billable work.
- Use a single end-to-end deadline across local lookup, cache, web, extraction,
  and validation.

## Files it may touch

Logical boundaries, exact filenames/extensions frozen at Gate 0:

- Feature 1's existing web-tools/provider-admission and operation-status
  boundaries.
- Feature 8's existing cache lookup, web-recipe validation, and permitted
  persistence boundary.
- Shared provider configuration/secret references only after provider approval.
- `tests/integration/` with fake web providers, cache, budget controller, and
  disposable database.

Do not add a second provider client, Feature 5 cache table, worker, queue, or
service.

## Tests — errors first

1. Fresh permitted cache hit returns a candidate without calling the provider.
2. Cache lookup/database unavailable does not bypass permission or budget
   checks to call the provider.
3. Provider-wide budget/concurrency exhausted: no provider call; return a
   bounded outcome and use local recovery.
4. Concurrent identical cache misses share one provider call where the
   existing boundary supports single-flight.
5. Provider timeout/ambiguous completion remains pending/unknown; retry does
   not blindly repeat billable work.
6. Zero web results and provider failure remain distinct statuses.
7. Missing/invalid URL, required fields, field limits, unsafe content, or
   failed display permission is rejected.
8. Cache permission absent but display permitted: show transiently and do not
   persist.
9. Cache permission and quality pass: idempotent write records source URL,
   permission evidence, provenance, pricing/parser version, and expiry.
10. Cache-write timeout is reconciled by the same key before reporting
    cached/transient/unknown status.
11. End-to-end deadline exhaustion stops remaining calls and returns a typed
    timeout/pending result.

## Done checklist

- [ ] F5-D02–D06 and F5-D11–D13 are answered with Feature 1/8 owners.
- [ ] Cache-first behavior avoids provider calls on fresh permitted hits.
- [ ] Display and cache permission are checked separately.
- [ ] Provider-wide quota, concurrency, spend, and retry controls are enforced
  across app instances.
- [ ] Extraction bounds and display/cache quality gates are approved and
  server-side.
- [ ] Ambiguous provider and cache-write outcomes are reconciled or returned as
  pending/unknown, never guessed.
- [ ] Focused contract/integration tests pass in Docker.

## Open items before execution

- Close Gates 2 and 4: provider, terms, quality limits, cache policy, budgets,
  idempotency/status, and deadline.
- Confirm Feature 1/8 provider, cache, and operation contracts.
- Design and plan approval are required before implementation.

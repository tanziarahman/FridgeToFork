# Feature 5 Independent Design Review

## Review scope and status

Independent reliability, cost, and simplicity reviews have returned. Their
numbered findings and dispositions are below. The security review is still
underway; its findings will be added before design approval.

## Cost reviewer

### COST-1 — Medium: Cache was not checked before provider calls

**Finding:** Repeated local misses could call the web provider even when a
permitted fresh recipe was already cached.

**Disposition — Fixed in design:** Feature 1 checks Feature 8's permitted,
unexpired cache before provider admission. Cache key/freshness and
single-flight rules are owner decisions in F5-D04.

### COST-2 — Medium: Local search could pay for unnecessary model parsing

**Finding:** The generic Feature 1 workflow could invoke an LLM before a typed
dish-name lookup that needs no interpretation.

**Disposition — Fixed:** Typed dish-name requests bypass LLM interpretation
before local search. If the LLM is used to phrase a response, it runs only
after candidate selection under Feature 1's bounded per-turn limits.

### COST-3 — Medium: No shared provider-wide cost/admission cap

**Finding:** Per-account limits alone do not control aggregate quotas or costs
across accounts, concurrent requests, and app instances.

**Disposition — Fixed with an owner gate:** Feature 1's existing web-tools
boundary now includes coordinated provider-wide quota, concurrency, and cost
admission. Numeric caps and stop/degrade thresholds are pending in F5-D06 and
must be approved before provider-backed release.

### COST-4 — Low: Usage could not be tied to spend

**Finding:** Metrics lacked billed-unit and pricing-version details for
attributing actual provider spend.

**Disposition — Fixed with an owner gate:** The design requires redacted
per-operation usage records (provider, operation, billed units, pricing
version, outcome) and budget alerts. Thresholds remain pending in F5-D06.

## Simplicity reviewer

### SIM-1 — High: Fallback decision had competing owners

**Finding:** Feature 5 appeared to own the local-first/fallback decision even
though Feature 1 owns orchestration and Feature 8 owns plausibility evaluation.

**Disposition — Fixed:** Feature 8 returns explicit `PLAUSIBLE`, `WEAK_ONLY`,
  or `NONE` status; Feature 1 decides whether to invoke web search. Feature 5
  documents the behavior and shared contract only.

### SIM-2 — Medium: Request mixed intent with transport metadata

**Finding:** The Feature 5 domain request duplicated Feature 1 session,
idempotency, and correlation concerns.

**Disposition — Fixed:** `DishSearchIntent` contains the dish name and approved
Feature 3 filters only. Session, conversation, idempotency, and correlation
metadata use Feature 1's existing request envelope.

### SIM-3 — Medium: No-result recovery varied by failure branch

**Finding:** Provider failure and invalid extraction led to different
recovery behavior without a clear product reason.

**Disposition — Fixed:** All no-usable-web outcomes use one local recovery
path for eligible near-misses and catalogue-backed similar dishes. Provider
failure, zero web results, invalid extraction, and budget exhaustion retain
distinct status reasons.

## Reliability reviewer

### REL-1 — Medium: Provider timeout could cause duplicate billable work

**Finding:** The provider may complete a search after the application times
out; application idempotency alone may not make the provider operation
idempotent.

**Disposition — Partially fixed; owner decision remains:** The design requires
Feature 1's durable operation status, provider idempotency where supported,
and a pending/unknown outcome instead of blind redispatch. Provider support and
reconciliation behavior remain open in F5-D11.

### REL-2 — Medium: Cache write timeout could misreport storage

**Finding:** A database write may commit despite a timeout, leading to
duplicate entries or a false transient-only/cached status.

**Disposition — Partially fixed; owner decision remains:** Feature 8 cache
writes are idempotent and reconcile ambiguous commits by the same key before
reporting status. The key and exact reconciliation contract remain open in
F5-D12.

### REL-3 — Medium: Successful web search with zero results was not explicit

**Finding:** “No pages found” could be confused with provider failure and skip
the proper local recovery path.

**Disposition — Fixed:** The domain model distinguishes `WEB_NO_RESULTS`,
`WEB_PROVIDER_FAILURE`, and `NO_RELIABLE_RESULT`; zero results and provider
failure both use the same local recovery while preserving their reason.

### REL-4 — Low: No shared end-to-end deadline

**Finding:** Sequential local, cache, provider, extraction, and fallback
timeouts could exceed a reasonable user wait.

**Disposition — Fixed with an owner gate:** The design requires one end-to-end
deadline passed through stages, with time reserved for recovery. Numeric
targets remain open in F5-D13.

## Security reviewer

**Status:** Review in progress. Findings and dispositions will be appended
before the design is presented for owner approval.

## Open items at this planning checkpoint

- Add and disposition security-review findings when returned.
- Resolve F5-D04/F5-D06/F5-D11–F5-D13: source permissions/cache policy,
  provider-wide budgets, ambiguous provider/cache outcomes, and total deadline.
- Owner answers, Feature 1/8/6 contracts, and design approval remain
  prerequisites to implementation. Feature 1 Gate 0 runtime is closed.

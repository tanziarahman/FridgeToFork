# Technical Decisions and Reasoning

| Decision | Status | Reasoning |
|---|---|---|
| Keep the application a modular monolith, integrated with Feature 1's managed identity and application-owned data. | Approved direction | Reuses the approved project architecture and avoids premature service boundaries. |
| Use a reviewed, versioned data snapshot as the normal search source. | Proposed | Gives reproducible search behavior and protects requests from upstream API availability and rate limits. |
| Use `IndianFoodDatasetCSV.csv` as the authoritative recipe source; treat `recipes_with_nutrients.csv` and related outputs as derived candidates. | Owner-confirmed for the local demo | The owner confirmed the raw source on 2026-12-23. The 6,865-row nutrient export omits six source IDs and differs from the calorie export for 2,570 recipes. Reconcile lineage and quality-gate a rebuilt snapshot; never overwrite existing source/derived files. |
| Use `Srno` as the source recipe identity; never use title as a unique key. | Proposed | `Srno` is unique in the current source/output; the current source has 131 duplicate translated-title groups (262 rows), and titles remain non-unique. |
| Preserve ingredient-line and USDA match provenance in the application data. | Proposed | Needed to explain estimates, investigate wrong matches, and recompute recipe totals. |
| Treat USDA search matches as candidates until a versioned mapping is approved. | Proposed resolution to security review | Similarity scores are not calibrated confidence; only `approved` mappings from a reviewed registry/alias rule can qualify for hard nutrition matches. Unknown candidates remain `pending_review`; rejected mappings cannot be reused. |
| Store a version/hash and transform version for each imported snapshot. | Proposed | Enables reproducibility, rollback, and data lineage when parsers, aliases, or calculations change. |
| Bootstrap Feature 8 snapshot tables with idempotent in-transaction DDL until a migration framework is approved. | Implemented for Slice 2 | The shared runtime has no migration dependency; unqualified table names honor PostgreSQL `search_path` for isolated test schemas. |
| Keep nutrition as an estimate and separate “unknown” from numeric zero. | Approved behavior | Numeric display/filtering depends on user intent and data confidence. |
| Use an asynchronous, idempotent worker for missing USDA lookups. | Selected direction | The owner agreed to use the existing code when adequate data exist, without blocking the user request, and cache results for future searches. |
| Keep approved data snapshots immutable; store later successful enrichment in a separate overlay tied to the base snapshot and transform version. | Proposed resolution to builder review | Preserves reproducibility while allowing future searches to use approved missing-data results. Failed or uncertain enrichment stays out of the eligible overlay. |
| Make enrichment jobs ingredient-scoped; derive nutrition overlays for affected recipes. | Proposed resolution to builder review | Matches the existing USDA lookup granularity and avoids ambiguous recipe-or-ingredient job targets. Ingredient mappings are cached once; recipe aggregates record the mapping revision they used. |
| Pin each request to one active snapshot version; promote/rollback through an atomic active-pointer change. | Proposed resolution to builder review | Prevents mixed-version reads and ensures overlays are applied only to the snapshot they reference. |
| Separate recipe-match plausibility from nutrition eligibility. | Selected behavior | Keep a plausible local dish candidate visible as a disclosed near-miss when it fails a hard preference. That preference miss alone does not trigger web fallback; Feature 5 may fall back only when no plausible local dish candidate exists. Ingredient search remains local-only. |
| Require a strict quality gate for hard nutrition matches. | Owner confirmed policy | Quantities must be known, requested nutrient values present, USDA mappings approved, servings valid, and no unresolved quality flags. Assumed/default/missing data remain estimates or near-misses. Per F3-D23, no calculated-but-estimated calories satisfy a strict calorie limit, even when other quality checks pass. |
| Persist enrichment jobs with idempotency keys, expiring leases, bounded retries, and terminal review/no-match states. | Proposed resolution to builder review | Enables safe recovery from worker interruption and concurrent requests without duplicate or lower-quality overwrites. |
| Produce a durable quality report and require a separate explicit promotion action. | Proposed resolution to builder review | The owner can inspect a human-readable report before the staging snapshot becomes active. |
| Use a database-backed job table initially; do not add a queue container until measured throughput requires it. | Proposed | Fits the modular monolith and limits local Docker complexity; the selected database must support safe claiming/retry semantics. |
| Keep snapshot import/recalculation offline by default; make USDA refresh an explicit dry-run/confirm operation. | Proposed resolution to cost review | Prevents a routine import or rebuild from unexpectedly issuing thousands of API requests. |
| Share USDA rate limiting across data-prep and background workers; start with one worker. | Proposed resolution to reliability/cost review | Avoids each process independently exceeding a provider quota; scale only after measured backlog justifies it. |
| Cache USDA no-match/provider-failure outcomes with distinct states and a recheck time. | Proposed | Prevents every user search from repeating the same failing lookup; only explicit refresh or an expired retry window retries it. |
| Keep main/optional ingredient classification separate from gram parsing and persist it once per recipe. | Approved behavior direction | Ingredient role is semantic; quantity alone cannot reliably determine whether an item is central or a garnish/spice. |
| Keep recipe search/ranking deterministic. | Approved project rule | The LLM interprets prompts and explains results; application logic applies filters and ranks only returned records. |
| Cache web recipes separately, only when source terms permit. | Approved behavior direction | Preserves the “From the web” distinction and respects source attribution/reuse conditions. |
| Reuse the shared runtime. | Approved (Gate 0) | Python 3.12, FastAPI/Uvicorn, PostgreSQL 16, pytest, and Docker Compose are approved. The UI framework and external provider choices remain open. |
| Assign ingredient matching and ranking to Feature 4. | Owner-confirmed | Feature 8 provides canonical terms, prepared roles, eligible snapshot-bound records, and preference evidence; Feature 4 compares ingredient fit and ranks candidates for Feature 6. |

## Proposed snapshot promotion policy

The data-preparation job writes a new staging snapshot and a machine-readable
quality report. It may become active only after required gates pass and the
owner approves the report. Promotion should be atomic; failure leaves the
previous active snapshot untouched.

The implementation must not interpret a low similarity score as a calibrated
probability. The current matcher can produce scores greater than 1.0; a
replacement or validation layer needs a documented, measured threshold and
false-match review before those scores can authorize hard nutrition matches.

## Proposed enrichment lifecycle

`pending → running → succeeded | needs_review | no_match | retry_wait | failed_permanent`

- The idempotency key includes canonical ingredient, base snapshot version,
  and transformation version.
- A newly fetched USDA candidate starts `pending_review`; the worker cannot
  auto-approve it from its similarity score. Only an explicit reviewed mapping
  or a previously approved versioned alias may make it eligible.
- A retry cannot create duplicate cache entries or overwrite a better reviewed
  match with a lower-quality candidate.
- Only successful, quality-approved enrichment updates future hard-match
  eligibility.
- Keep the API key only in the data-preparation/worker environment, never in
  the UI, prompt, exported CSV, logs, or request URL.

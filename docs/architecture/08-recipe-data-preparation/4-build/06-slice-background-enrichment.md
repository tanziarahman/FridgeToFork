# Slice 6 — Background USDA Enrichment

**Risk:** High — external API use, concurrency, and data-quality changes.

**Depends on:** Slice 5 and Gate 4. Do not start until hard-match eligibility,
provider terms, and shared USDA rate limiting are specified.

## Behavior

Only when the user explicitly requests nutrition and a candidate is missing
reliable data, enqueue one idempotent job per canonical ingredient. The
current request returns promptly with an unavailable/near-miss status; it
does not wait for USDA. The worker claims a leased job, consults the shared
rate limiter and cache, looks up the ingredient, and saves a candidate
mapping. An unreviewed candidate stays `pending_review`; only an approved
mapping that passes the strict quality gate writes an ingredient overlay and
recomputes affected recipe-nutrition overlays. Future searches use the
quality-approved overlay for the exact snapshot version.

## Files it may touch

- Ingredient-scoped enrichment-job model/repository, lease/fencing, retry
  policy, and shared provider quota coordinator under
  `src/recipe_data/enrichment/`.
- USDA FDC adapter that reuses the existing nutrition lookup/cache logic
  behind a tested boundary.
- Mapping-review state and immutable-snapshot ingredient/recipe overlays.
- Worker entry point and Docker worker profile using the application image.
- UI status for pending, needs-review, no-match, and completed enrichment.
- Tests under `tests/recipe_data/enrichment/` and
  `tests/catalog/nutrition/`.

Do not modify or overwrite `recipe-data/.env`, source CSVs, or existing cache
files as part of this slice.

## Tests — errors first

1. Invalid credentials, malformed query, quota exhaustion, timeout, and
   provider 5xx produce bounded retry or terminal status; none returns a
   success-shaped zero.
2. Repeating the same ingredient/snapshot/transform request creates one
   idempotent job and one cache candidate.
3. A worker whose lease generation is stale cannot commit a mapping or
   overlay after another worker reclaims the job.
4. A low-confidence, pending, rejected, or nutrient-incomplete mapping cannot
   satisfy a hard nutrition constraint or overwrite an approved mapping.
5. Concurrent prep and worker requests share one quota coordinator; refresh
   dry-run reports expected call volume before any API call.
6. A valid, approved lookup creates an ingredient overlay and recomputes
   affected recipe values without changing the immutable base snapshot.
7. Normal searches with no explicit nutrition request make no USDA calls.

## Done checklist

- [ ] Gate 4 is recorded.
- [ ] USDA key is available only in the worker/explicit-refresh environment,
  never in the app/browser or request URL.
- [ ] Job keys, leases, fencing generations, stale recovery, retryable and
  terminal errors are implemented/tested.
- [ ] USDA negatives/failures are cached with a reviewable recheck policy.
- [ ] Candidate mappings remain pending until approved; score alone does not
  approve.
- [ ] Base snapshot is immutable; overlays are tied to snapshot and transform
  versions.
- [ ] Worker returns a useful status to the user without blocking the request.


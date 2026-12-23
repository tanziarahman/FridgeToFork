# Open Decisions

The owner has agreed on the product behavior listed in
`1-discovery/01-discovery-notes.md` and the background-enrichment direction.
These items still need resolution before the design is final or implementation
begins.

## Stack and provider decisions

1. UI framework and external identity/model/search/classifier providers. The
   shared runtime is approved under Feature 1 Gate 0: Python 3.12,
   FastAPI/Uvicorn, PostgreSQL 16, pytest, and Docker Compose.
2. USDA FoodData Central API policy/terms, key storage, data types to prefer,
   and whether current per-IP quotas allow the desired refresh/enrichment rate.
3. Web search/recipe extraction provider and any required source-domain,
   attribution, or cache rules.
4. Optional classifier provider/model, data-retention terms, and whether
   classification is model-generated, rules-assisted, or manually curated.
5. Public redistribution/license/attribution requirements for the source
   dataset and the terms for retained web content. The owner approved local
   demo use/retention of the existing dataset on 2026-12-23; do not infer
   permission to redistribute it publicly.

## Data acceptance and operations

6. Calibrate alias auto-approval and plausible quantity/range rules. The
   baseline policy is fixed: a USDA similarity score alone never approves a
   mapping; mappings have `pending_review`/`approved`/`rejected` state with
   review provenance. Unknown/assumed/default/missing data or unresolved
   review flags cannot qualify as hard matches. The exact CLI/UI used to record
   a human review can be finalized with the stack.
7. How to reconcile and regenerate the existing `ingredient_nutrients.csv`,
   `kcal_cache.json`, and `recipes_with_nutrients.csv` without accepting stale
   cache/export combinations. Set the negative-cache recheck/expiry interval
   for no-match and provider-failure results.
8. Which quality outliers must be fixed, quarantined, or excluded before first
   snapshot promotion.
9. Snapshot version naming, retention, update cadence, and rollback policy.
10. Main/optional classification method/provider and exact review workflow.
    F9-D04 confidence thresholds are owner-approved for the demo; any later
    change requires renewed owner approval.
11. Web-recipe cache retention/expiry and the evidence required to retain a
    page's extracted content under source terms.
12. Local fuzzy dish-name “plausible match” evaluation and threshold for web
    fallback. A strict-preference miss alone does not trigger fallback.
13. Monthly/peak cost envelope and workload assumptions for LLM turns, web
    searches/extractions, USDA lookups, storage, and hosting. Dollar estimates
    are not supportable until providers/pricing are selected.
14. Per-request caps: LLM calls/input/output tokens, web results/pages
    extracted, and enrichment jobs. Recommended starting points are one LLM
    call per user turn, bounded context/output, and small web result caps; exact
    numeric caps depend on provider/context choices.
15. Classifier batch size, per-snapshot call budget, and dry-run report. If a
    model classifier is selected, process and cache once per recipe/version;
    no request-time classification.
16. Confirm the local review/promotion interface for snapshots. Proposed
    default: inspect a durable quality report, then run a separate explicit
    promotion command; no automatic promotion.
17. Decide how the UI communicates enrichment states (`pending`,
    `needs_review`, `no_match`, `failed`) when the current request returns
    before the background lookup completes.
18. Demo data-cleanup/retention periods for superseded snapshots, overlays,
    terminal jobs, and permitted web-cache entries. Production backup/recovery
    objectives and restore drills are out of scope; privacy and source-term
    deletion obligations remain in scope.

## Proposed defaults for review

- Reuse PostgreSQL 16 in the existing application-owned data boundary.
- Stage a new data snapshot and report all quality issues before atomic
  promotion; retain the old active snapshot on rejection/failure.
- Use `Srno` for source identity, preserve duplicate names, and preserve
  per-line/per-match provenance.
- Keep missing/uncertain values distinct from zero and never treat them as
  hard-target matches.
- Limit USDA API credentials to the batch-preparation and background-worker
  environments; do not send them in user-facing requests.
- Make data-prep import offline by default; require a dry-run and explicit
  approval before USDA refresh calls.
- Use a database-backed job table initially and one separate worker process
  from the same application image.
- Treat the `recipes_with_nutrients.csv` file as a candidate input only after
  cache/export reconciliation and quality review.

These are recommendations, not new owner-approved decisions. Production SLOs,
backup/restore objectives, and production readiness are out of scope for this
non-production project; provider-cost limits and data/source-term safeguards
remain in scope.

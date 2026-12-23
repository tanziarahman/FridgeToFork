# Options and Recommendation

## Context

`recipe-data/` contains the 6,871-row source recipe CSV, preparation notebooks,
ingredient-gram parsing code, USDA FoodData Central API lookup code, and
several derived CSV/JSON datasets. The latest candidate recipe export is
`recipe_project/recipes_with_nutrients.csv`, but discovery found output/cache
mismatches, unreliable ingredient matches, and implausible quantities that
must pass a quality gate before app use.

The app must search local data first, only consider nutrition when requested,
and use web fallback for dish-name searches only when no plausible local dish
candidate exists. A preference-only miss does not trigger web fallback. The
owner has already agreed that missing nutrition may trigger background USDA enrichment
when the ingredient data is sufficient.

## Option A — Reviewed snapshot only

Prepare, validate, and version a complete recipe/nutrition snapshot offline.
Import it into the application data store. User searches read only the
approved snapshot; missing nutrition remains unavailable until the next
deliberate data-preparation and review run.

**Advantages**

- Simplest runtime: no USDA call or enrichment job during normal app use.
- Highly reproducible searches against an identified snapshot.
- Easier to audit, roll back, and protect the user request path from API
  outages or rate limits.
- Appropriate for the current ~6,800 recipes.

**Disadvantages**

- Missing ingredient nutrition stays missing until a new full/partial batch is
  prepared and reviewed.
- Requires manual maintenance and delays improvements to incomplete recipes.

**Complexity:** Low.
**Scalability:** Strong for the current dataset; reads scale with app/database
capacity.
**Maintainability:** High if snapshots and transforms are versioned.

## Option B — Reviewed snapshot plus background enrichment (recommended)

Start with the same validated, versioned snapshot. When a user explicitly
requests nutrition and a recipe lacks reliable values, persist an idempotent
enrichment job. A background worker uses the existing ingredient parser and
USDA lookup/cache code, computes recipe totals only when ingredient weights
and matches meet the quality rules, then stores provenance and results for
future searches. The current request is never blocked waiting for USDA. If
enrichment cannot establish a reliable value, keep the recipe marked unknown
or estimated and use the agreed web/near-match response.

**Advantages**

- Uses the reviewed local snapshot for fast, predictable normal searches.
- Gradually fills real data gaps without putting USDA latency or quotas in the
  interactive request path.
- Reuses the existing lookup/cache work and improves future searches.
- Can report lookup status and retain the match/quality evidence.

**Disadvantages**

- Adds background-job state, idempotency, retry, and concurrency handling.
- Enrichment quality must be guarded; a cached but wrong match could spread to
  many future searches.
- Requires a clear state for “pending,” “no reliable match,” and “needs
  review.”

**Complexity:** Moderate.
**Scalability:** Scales the worker independently if enrichment volume grows;
the database remains the shared coordination point.
**Maintainability:** Good with an explicit job lifecycle and versioned
provenance; more moving parts than Option A.

## Recommendation and decision

**Recommend Option B.** The owner approved background lookup for
missing nutrition, with the conditions that it uses the existing USDA-backed
code only when sufficient ingredient data exists, does not block the search,
and caches results for future requests. Option B records that behavior while
retaining Option A's reviewed snapshot as the trusted baseline.

This design keeps the overall application a modular monolith. The nutrition
worker and one-shot data-preparation job are separate runtime processes using
the same application code/image, not independently designed microservices.
Feature 9's offline classification batch runs in the one-shot data-preparation
process and does not add another worker.

**Decision:** The owner selected Option B (“Reviewed snapshot plus background
enrichment”). The worker and one-shot data-preparation job are separate runtime
processes using the same application code/image, not independently designed
microservices. This preserves the already approved modular-monolith direction.

For a hard nutrition match, a recipe must have valid servings, known ingredient
quantities, approved USDA mappings, and the requested nutrient available for
every ingredient. Assumed/default-density/missing quantities, unresolved
matches, or review/outlier flags make it an estimate/near-miss, not a match.
The exact calibrated alias/mapping rules remain to be established from the
dataset.

**Approval status:** The owner approved the Feature 8 design and build plan on
2026-12-23. Do not start a slice until its data/provider decisions and gates
are closed; Gate 1's source bundle and Gate 2's mapping/role policy remain
prerequisites for their dependent slices.

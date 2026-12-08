# Component Interactions and Workflows

## 1. Prepare and promote a local data snapshot

```mermaid
sequenceDiagram
    actor Owner
    participant Prep as Data-prep job
    participant Files as Source CSVs and USDA cache
    participant DB as Application database
    participant Gate as Validation/review gate
    participant Report as Host-visible report directory

    Owner->>Prep: Start import for a named snapshot version
    Prep->>Files: Read source recipe and ingredient lookup data
    Prep->>Prep: Parse and normalize recipe/ingredient fields
    Prep->>Prep: Recompute nutrition and quality indicators
    Prep->>DB: Write staging snapshot and import manifest
    Prep->>Report: Write quality-report.json and quality-report.md
    Report-->>Owner: Review counts, outliers, and candidate USDA mappings with impact
    Owner->>Gate: Approve/reject mappings; uncertain matches remain pending_review
    alt Snapshot passes owner-approved gates
        Owner->>Gate: Explicitly approve this snapshot version
        Gate->>DB: Atomically promote staging snapshot
    else Validation/review fails
        Owner->>Gate: Reject or request correction
        Gate->>DB: Keep previous snapshot active
    end
```

The importer must be repeatable and idempotent for a given source hash and
transformation version. An interrupted or rejected import cannot partially
replace the active catalog.
Unapproved mapping candidates may remain in a promoted snapshot for non-hard
search/display, but they cannot contribute to a hard nutrition match until
their mapping status becomes `approved`.

## 2. Search a local dataset

```mermaid
sequenceDiagram
    actor User
    participant UI as Recipe Agent UI
    participant App as Modular application
    participant Data as Search/quality modules
    participant DB as Active data snapshot

    User->>UI: Submit free-form prompt
    UI->>App: Prompt + active conversation + authenticated session
    App->>App: Parse intent and clarify if ambiguous
    App->>Data: Search dish, main ingredients, and explicit constraints
    Data->>DB: Fetch recipe candidates and saved quality metadata
    DB-->>Data: Candidate recipes and ingredient/nutrition data
    Data->>Data: Enforce hard constraints and rank candidates
    Data-->>App: Ranked candidates, provenance, quality and unmet constraints
    App-->>UI: Results and optional nutrition facts
```

Nutrition values are not used in filtering or ranking unless requested.
If requested, hard limits are applied only to candidates that pass the approved
quality gate. Apply hard limits first, then full main-ingredient matches, then
requested soft nutrition goals. Partial ingredient matches are separately
labeled.

## 3. Missing nutrition: background enrichment

```mermaid
sequenceDiagram
    actor User
    participant App as Recipe Agent application
    participant DB as Application database
    participant Worker as Nutrition worker
    participant USDA as USDA FoodData Central API

    User->>App: Request a recipe with a numeric nutrition constraint
    App->>DB: Search active snapshot for reliable candidates
    DB-->>App: Plausible recipe exists but its nutrition is missing/unreliable
    App->>DB: Enqueue missing canonical-ingredient jobs
    App-->>User: Keep local recipe visible as a disclosed near-miss
    Worker->>DB: Claim ingredient job with lease generation
    Worker->>USDA: Look up that canonical ingredient
    USDA-->>Worker: Ingredient nutrition records or no reliable match
    Worker->>Worker: Validate mapping and strict quantity/nutrient quality gates
    alt Mapping is approved and quality gates pass
        Worker->>DB: Write ingredient overlay and mark job succeeded
        Worker->>DB: Recompute affected recipe nutrition overlays
    else Insufficient or uncertain data
        Worker->>DB: Save candidate mapping as pending review
        Worker->>DB: Mark job needs_review or no_match
    end
    App->>DB: Future requests pin snapshot and apply approved matching overlays
```

The user request does not wait on USDA. If data are inadequate, the job records
that outcome and the recipe remains ineligible for a hard numeric match.
The user can still see an explicitly labeled estimate or near-miss according
to the search policy.

Jobs are ingredient-scoped and use a unique key derived from the base snapshot,
canonical ingredient, and transformation version. Claims carry an owner and
monotonically increasing lease generation; completion is accepted only from
the current generation. An expired `running` job can be reclaimed. Retry only
transient network, server, or rate-limit failures with bounded backoff. Invalid
credentials and invalid requests are terminal until configuration/data is
corrected. A job may not overwrite an already approved higher-quality mapping.
On successful ingredient enrichment, affected recipe nutrition overlays are
recomputed from the pinned snapshot's ingredient lines and approved mappings.

## 4. Web fallback and caching

1. Keep plausible local recipe candidates distinct from nutrition eligibility.
   If a hard nutrition request has no eligible local result, retain local
   candidates as disclosed near-misses while continuing fallback.
2. If there is no plausible local recipe candidate, or no qualifying candidate
   for the user's active hard constraints, call the selected web search
   provider.
3. Accept only recipe-shaped results with a source URL, ingredients,
   quantities, and instructions.
4. Keep web recipes separate from the curated local snapshot and tag them
   **From the web**.
5. If nutrition is requested, run the approved USDA calculation only when the
   extracted quantities and ingredient coverage meet the same quality gate.
6. Cache for reuse only when the source's terms permit it; retain source URL,
   fetch date, extraction status, and expiry.
7. If exact numeric matches are absent, show the closest measurable candidate
   as a near-miss and state which constraint it misses. If nutrition cannot
   be compared reliably, say so instead of inventing a ranking.

## Failure behavior

- Invalid or corrupt snapshot: reject promotion; keep the prior active snapshot.
- Database unavailable: fail the search/import safely; do not return
  success-shaped empty data.
- USDA timeout, rate limit, or no match: persist a bounded job outcome,
  preserve the currently active snapshot, and do not claim exact nutrition.
- Web provider failure or malformed page: use local candidates if any;
  otherwise explain that no reliable result was found.
- Classification uncertainty: mark for review; do not silently treat an
  uncertain role as a confirmed main ingredient.

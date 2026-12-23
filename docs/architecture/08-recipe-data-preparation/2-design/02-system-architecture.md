# System Architecture

## Scope and boundaries

This feature prepares and serves recipe/catalog data derived from the source
recipe collection and USDA FoodData Central. It covers:

- reproducible import and validation of versioned recipe snapshots;
- ingredient-line parsing, gram estimates, and status/provenance;
- ingredient-level USDA nutrition lookup/cache and recipe-level aggregates;
- one-time main/optional ingredient classification with uncertainty review;
- authoritative recipe/cuisine/preference filtering and data reads for the
  dish-name and ingredient-search features;
- background enrichment for missing nutrition;
- web fallback and optional web-recipe caching.

Account identity and chat persistence are owned by Feature 1. The Recipe Agent
application calls this feature with the authenticated user's current request
and the active conversation only. No user-wide chat memory is added here.

Feature 1 continues to own the UI, authentication, conversation orchestration,
LLM response wording, and web-tool orchestration. Feature 8 adds data
preparation, catalog/nutrition query modules, quality gates, and enrichment
processing inside that existing application boundary; it is not a second UI or
API service.

Feature 1 Gate 0 approved Python 3.12, FastAPI/Uvicorn, PostgreSQL 16, pytest,
and the shared Docker runtime. The diagrams remain logical. The UI framework,
identity/search providers, and optional classifier/model provider remain open.

## Logical components

- **Feature 1 application (host boundary):** owns UI, authentication,
  conversation state, prompt interpretation, and web-tool orchestration. It
  calls Feature 8 modules with structured intent and the active conversation
  boundary.
- **Feature 8 catalog/query module:** queries the active immutable snapshot,
  approved enrichment overlays, and ingredient/role data; resolves user
  ingredient terms; applies cuisine and strict preference eligibility; returns
  candidate records and preference/data-quality evidence, including eligible
  soft-goal evidence through Feature 4's
  `Feature8CatalogPort.query_ingredient_candidates` contract. It does not
  compare the user's ingredient list with recipe roles or rank ingredient fit.
- **Feature 4 ingredient-search module:** compares Feature 8's recognized user
  ingredients with saved essential/optional recipe roles, ranks full/partial
  matches, and returns missing-essential details to Feature 6. The typed
  request/result contract is owned by Feature 4 and implemented by Feature 8.
- **Nutrition quality gate:** decides whether a recipe may count toward a hard
  numeric target. Existing `calories_complete` alone is insufficient.
- **Data-preparation job:** creates an `ImportRun`, imports CSV inputs into
  isolated staging, validates source hashes/counts, relationships, units, and
  quality, then promotes an approved snapshot.
- **Ingredient normalization/role module:** keeps raw ingredient text,
  canonical names/aliases, gram-conversion statuses, and main/optional
  classifications.
- **Nutrition enrichment worker:** processes ingredient-scoped idempotent jobs
  using the existing USDA FDC client, respecting shared rate limits and
  writing versioned ingredient/derived-recipe overlays with match provenance.
- **Web-recipe data boundary:** accepts structured extraction from Feature 1's
  web tools, validates required recipe fields, preserves the “From the web”
  source tag, and persists content only when reuse terms permit. Search/API
  orchestration remains owned by Feature 1.
- **Application data store:** holds import manifests, immutable catalog
  snapshots, the active-snapshot pointer, versioned ingredient/recipe
  nutrition overlays, ingredient lines/mappings, classifications, enrichment
  jobs, and permitted web-recipe records.
- **External providers:** the Feature 1 response-generation LLM and web tools;
  USDA FoodData Central is called only from approved prep/background
  boundaries. A classification model is optional and is not committed; manual
  or rules-assisted review may be used instead. No USDA call is synchronous
  in ordinary local search.

## Container/context view

```mermaid
flowchart LR
    U[User] --> F1[Feature 1 app: UI, auth, chat, orchestration]
    F1 --> Q[Feature 8 catalog/query modules]
    Q --> G[Data quality and hard-constraint gate]
    G --> DB[(Application data store)]
    F1 --> W[Feature 1 web tools]
    W --> DB
    Q --> J[Durable enrichment job]
    J --> DB
    Worker[Nutrition enrichment worker] --> J
    Worker --> FDC[USDA FoodData Central API]
    Worker --> DB
    Source[Versioned recipe/USDA-derived files] --> Prep[One-shot data-prep job]
    Prep --> Stage[Staging snapshot and validation]
    Stage --> DB
    Classifier[Optional classifier if selected] --> Prep
```

Feature 1 dispatches ingredient requests to Feature 4 and dish requests to
Feature 5. Both query Feature 8's catalogue modules using the active snapshot
pointer. Each request pins one snapshot version for all reads. Feature 8
resolves ingredient terms and applies cuisine/preference eligibility; Feature
4 compares ingredient roles and ranks ingredient fit, while Feature 5 ranks
dish relevance. Only an explicit nutrition request may enqueue missing-data
enrichment. The worker writes an approved versioned overlay tied to that
snapshot; it does not mutate the base snapshot or hold the user's request open.
Promotion and rollback atomically change the active pointer; overlays are
applied only to the exact snapshot version they reference.

## Query and fallback flow

```mermaid
flowchart TD
    A[Typed or free-form request] --> B{Intent clear?}
    B -->|No| C[Ask a clarification]
    B -->|Yes| D[Select dish or ingredient search path]
    D --> E[Feature 8 resolves terms and applies cuisine/preferences]
    E --> F{Nutrition requested?}
    F -->|Yes| H[Apply strict nutrition quality gate and hard constraints]
    F -->|No| G[Return eligible local candidates and evidence]
    H --> G
    G --> I{Search path?}
    I -->|Ingredients| J[Feature 4 compares roles and ranks ingredient fit]
    I -->|Dish name| K{Plausible local dish candidate?}
    K -->|Yes| L[Feature 5 ranks local dish candidates]
    K -->|No| W[Feature 5 may use approved web fallback]
    J --> M[Return local candidates and any unmet criteria]
    L --> M
    G --> N{Eligible nutrition missing and explicitly requested?}
    N -->|Yes| O[Queue bounded enrichment for future requests]
    N -->|No| M
    W --> X{Recipe fields sufficiently extracted?}
    X -->|No| Y[Keep local near-misses or report no reliable match]
    X -->|Yes| Z[Label From the web; check cache permission]
    Z --> AA{Nutrition requested?}
    AA -->|No| AB[Show web candidate; nutrition optional]
    AA -->|Yes| AC{Ingredient data pass quality gate?}
    AC -->|Yes| AD[Calculate and label nutrition as estimated]
    AC -->|No| AE[Mark nutrition unverified; do not claim a match]
    M --> R[Show ranked candidates and any unmet criteria]
    Y --> R
    AB --> R
    AD --> R
    AE --> R
```

Hard limits are never silently relaxed. If no exact numeric match exists,
show the closest candidate only as a disclosed near-miss and state which limit
it misses. Qualitative goals such as “high protein” are soft ranking signals
and show the estimated values. Recipe-match plausibility and nutrition
eligibility are separate: an incomplete nutrition record does not erase an
otherwise plausible local recipe candidate. A preference-only miss never
triggers web fallback; Feature 5 may use fallback only when no plausible local
dish candidate exists. Feature 4's ingredient path is always local-only.

Feature 4 compares a user's ingredients with the prepared roles and orders
full/partial ingredient matches. Feature 8 supplies canonicalized user terms,
snapshot-bound recipe/role data, cuisine eligibility, and preference evidence.
Feature 4 may use eligible soft-goal evidence only after the owner-defined
ingredient-fit dimensions; it does not recalculate that evidence.

## Data-preparation flow

```mermaid
sequenceDiagram
    actor Owner
    participant Prep as Data-prep job
    participant Files as Source CSVs/cache
    participant DB as Staging/application DB
    participant Report as Host-visible quality report
    participant Gate as Validation/owner approval
    participant Catalog as Active catalog

    Owner->>Prep: Start versioned import/refresh
    Prep->>Files: Read source recipes and approved lookup exports
    Prep->>Prep: Parse, normalize, calculate, retain statuses/provenance
    Prep->>DB: Write ImportRun manifest and staging snapshot
    Prep->>Report: Write versioned JSON and human-readable report
    Report-->>Owner: Review duplicates, missing values, outliers, match uncertainty
    Owner->>Gate: Explicitly approve or reject snapshot version
    alt Approved
        Gate->>Catalog: Atomically swap active-snapshot pointer
    else Rejected
        Gate-->>Catalog: Keep previous snapshot active
    end
```

Snapshot preparation must be repeatable and must not replace the active
catalog if validation or owner review fails. The import manifest hashes the
source recipe CSV, cache/mapping exports, and derived outputs, and verifies
their lineage/`Srno` coverage before promotion. The current notebook outputs
have a known cache/export mismatch; the initial bundle must be reconciled or
regenerated rather than mixing those versions. Proposed local report location:
`recipe-data/reports/<snapshot-version>/`, exposed through a host-visible
volume. Promotion is a separate manual action, not an automatic side effect of
import. Proposed operator flow: inspect the report with
`data-prep review --snapshot <version>`, then explicitly approve using
`data-prep promote --snapshot <version>`. These are logical command names; the
executable and exact flags follow the approved shared runtime conventions.
`ImportRun` records
`building`, `validated`, `approved`, `promoted`, or `rejected` state plus
input hashes and expected/accepted/rejected row counts. Promotion requires a
completed run whose manifest and validation report agree.

## Snapshot and enrichment boundary

The base `DataSnapshot` is immutable after promotion. Ingredient-scoped
background jobs write `IngredientNutritionOverlay` records keyed to the base
snapshot, canonical ingredient, FDC mapping, and transform version. Approved
ingredient overlays trigger recomputation of affected recipes into
`RecipeNutritionOverlay` records. Searches combine the pinned base snapshot
with only overlays for that exact version. A later reviewed batch may
incorporate approved overlays into a new snapshot.

## Integration boundary

The recipe module receives a request and the active conversation context from
the application. It returns structured candidates, source/quality status, and
explanations. The language model may phrase the response but must not create
matches, alter ranking, invent nutrition, or fabricate links. User-specific
history and ownership checks remain with Feature 1.

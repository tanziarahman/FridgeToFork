# Domain Model

This is a logical model. It does not select a database engine or physical
schema. Use `Srno` from the source dataset as the stable source identifier;
recipe titles are not unique.

```mermaid
erDiagram
    IMPORT_RUN ||--o| DATA_SNAPSHOT : produces
    ACTIVE_SNAPSHOT_POINTER }o--|| DATA_SNAPSHOT : selects
    DATA_SNAPSHOT ||--o{ RECIPE : contains
    RECIPE ||--o{ RECIPE_INGREDIENT_LINE : has
    INGREDIENT ||--o{ RECIPE_INGREDIENT_LINE : canonicalizes
    DATA_SNAPSHOT ||--o{ INGREDIENT_NUTRITION : contains
    INGREDIENT ||--o{ INGREDIENT_NUTRITION : has_versions
    RECIPE ||--o| RECIPE_NUTRITION : summarizes
    RECIPE ||--o{ INGREDIENT_ROLE : classified_as
    ENRICHMENT_JOB }o--|| INGREDIENT : targets
    DATA_SNAPSHOT ||--o{ INGREDIENT_NUTRITION_OVERLAY : has_overlay
    INGREDIENT ||--o{ INGREDIENT_NUTRITION_OVERLAY : receives
    ENRICHMENT_JOB ||--o| INGREDIENT_NUTRITION_OVERLAY : may_produce
    DATA_SNAPSHOT ||--o{ RECIPE_NUTRITION_OVERLAY : has_derived_overlay
    RECIPE ||--o{ RECIPE_NUTRITION_OVERLAY : receives
    PROVIDER_RATE_LIMIT {
        string quota_scope
        datetime last_request_at
        string lease_owner
        datetime lease_expires_at
    }
    WEB_RECIPE_CACHE }o--o| DATA_SNAPSHOT : source_context

    IMPORT_RUN {
        string run_id
        string input_hashes
        string output_hashes
        string source_bundle_version
        string transform_version
        string status
        string lineage_status
        int expected_rows
        int accepted_rows
        int rejected_rows
        string report_path
    }
    ACTIVE_SNAPSHOT_POINTER {
        string slot
        string snapshot_version
        datetime changed_at
    }
    DATA_SNAPSHOT {
        string version
        string source_hash
        string transform_version
        string import_run_id
        datetime created_at
        string review_status
        int recipe_count
        string quality_report
    }
    RECIPE {
        string recipe_id
        string source_srno
        string snapshot_version
        string name
        string cuisine
        string course
        string diet
        string instructions
        string source_url
        int servings
    }
    RECIPE_INGREDIENT_LINE {
        string recipe_id
        int line_number
        string raw_text
        string canonical_ingredient
        string aliases
        float quantity
        string unit
        float grams_estimate
        string conversion_status
    }
    INGREDIENT {
        string canonical_name
        string aliases
    }
    INGREDIENT_NUTRITION {
        string snapshot_version
        string canonical_name
        string fdc_id
        string matched_description
        string data_type
        float match_score
        string mapping_review_status
        string review_basis
        string mapping_version
        string reviewed_by
        datetime reviewed_at
        string nutrients_per_100g
        datetime lookup_at
        datetime retry_after
        string quality_status
    }
    RECIPE_NUTRITION {
        string recipe_id
        string snapshot_version
        string totals
        string per_serving_values
        string quality_status
        string review_flags
    }
    INGREDIENT_ROLE {
        string recipe_id
        string canonical_name
        string role
        float confidence
        string classification_method
        string review_status
    }
    ENRICHMENT_JOB {
        string job_id
        string idempotency_key
        string canonical_ingredient
        string base_snapshot_version
        string transform_version
        string status
        int attempts
        string lease_owner
        int lease_generation
        datetime requested_at
        datetime lease_expires_at
        string last_error_category
    }
    INGREDIENT_NUTRITION_OVERLAY {
        string base_snapshot_version
        string transform_version
        string canonical_ingredient
        string fdc_id
        string matched_description
        string nutrients_per_100g
        string quality_status
        string mapping_review_status
        string review_basis
        datetime lookup_at
        datetime retry_after
        string reviewed_by
        datetime reviewed_at
        string provenance
    }
    RECIPE_NUTRITION_OVERLAY {
        string base_snapshot_version
        string transform_version
        string recipe_id
        string ingredient_mapping_revision
        string totals
        string per_serving_values
        string quality_status
        datetime created_at
    }
    WEB_RECIPE_CACHE {
        string source_url
        string extracted_recipe
        string terms_status
        datetime fetched_at
        datetime expires_at
    }
```

## Entity responsibilities

- **Import run:** records input hashes, transformation/configuration version,
  expected/accepted/rejected counts, report path, and lifecycle
  (`building`, `validated`, `approved`, `promoted`, `rejected`). Partial runs
  cannot be promoted.
- **Active snapshot pointer:** a single logical pointer selects the active
  snapshot. Promotion and rollback change this pointer atomically. Each search
  pins one version for all reads.
- **Data snapshot:** immutable identifier for source inputs, transformation
  version, generated time, row counts, quality summary, and owner review
  status. Promote only approved snapshots; never mutate a promoted snapshot.
- **Recipe:** recipe-level information from the chosen source. `source_srno`
  stays unique within its source; do not key by title. Keep source URL and
  source attribution.
- **Recipe ingredient line:** preserve raw source text alongside parsed
  quantity/unit, normalized name, gram estimate, and status (`ok`, `assumed`,
  `default_density`, `missing_piece`, `missing_unit`, `unparsed`, `zero`).
- **Ingredient nutrition:** one normalized ingredient-to-USDA mapping with
  FDC identity, data type, matched description, query, score, per-100g
  nutrients, lookup provenance, and explicit mapping review state/basis. A
  score is a heuristic, not a probability; a search result alone is only a
  candidate mapping.
- **Recipe nutrition:** derived total and per-serving estimates tied to a
  recipe/snapshot and a quality status. Keep “unknown” distinct from numeric
  zero.
- **Ingredient role:** persisted main/optional classification per recipe and
  canonical ingredient, including method, confidence, and review state.
- **Enrichment job:** ingredient-scoped, durable, and idempotent, keyed by
  canonical ingredient + base snapshot + transform version. It has a lease
  owner/generation/expiry for safe reclaim, bounded attempts, and terminal or
  review states. It must not contain credentials or full chat content.
- **Ingredient nutrition overlay:** stores one USDA mapping for a canonical
  ingredient against an immutable base snapshot. New USDA matches default to
  `pending_review`; only an approved mapping/overlay can be used for a hard
  nutrition match. Uncertain results stay `needs_review`.
- **Recipe nutrition overlay:** derived aggregates for recipes affected by an
  approved ingredient mapping. It records the base snapshot and mapping
  revision so stale aggregates cannot be applied after a mapping changes.
- **Web recipe cache:** separate web-sourced record with source URL, extraction
  provenance, fetch date, reuse/terms status, and expiry.

## Invariants

1. A recipe’s nutrition values are estimates derived from ingredient amounts
   and ingredient-level data; they are not laboratory measurements.
2. Base recipe nutrition references an immutable snapshot. Enrichment overlays
   are separately versioned and can only be applied when their base snapshot
   matches the request's pinned active version.
3. Missing values are represented as missing/unknown, never silently
   converted into a claim of zero nutrient content.
4. Hard nutrition matching requires a passed strict quality gate:
    positive/valid servings; known quantities for every ingredient line
    relevant to the requested nutrient; no assumed/default-density/missing/
    unparsed quantities; an approved USDA mapping with the requested nutrient
    present; and no unresolved recipe review flags. A score or
    `calories_complete` alone is insufficient. Calculated-but-estimated
    calories never satisfy a strict calorie limit (F3-D23), even when other
    quality checks pass.
5. Main/optional roles are saved once per recipe version, with uncertain
   classifications visible for review.
6. User-provided ingredient matches are based on canonical names/aliases but
   retain source text for audit.
7. Web recipes remain tagged separately from curated local recipes.
8. Imported or web content cannot override access control or agent behavior.
9. Feature 1 owns account and conversation data; this feature must not add
   cross-account or cross-conversation memory.

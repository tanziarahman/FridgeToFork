# Slice 2 — Import Snapshot and Show Quality Report

**Risk:** Highest — establishes the trusted data boundary used by every later
search.

**Depends on:** Slice 1 and Gate 1. `IndianFoodDatasetCSV.csv` is the
owner-confirmed recipe source. Existing nutrient, gram, and cache files are
derived candidates and must be reconciled before they contribute to a snapshot.

**Status:** Implemented test-first. Focused `tests/recipe_data` tests pass in
the shared Docker test profile; full `make test` passes (47 tests).

## Behavior

An operator selects a named recipe-data snapshot, runs an import, and sees a
human-readable quality report before promotion. The importer stages the
snapshot, validates source hashes and `Srno` coverage, and reports duplicate
IDs/titles, missing fields, unit outliers, missing nutrition, and USDA mapping
quality. It also freezes Feature 8's internal snapshot read model. Consumer
contracts remain owned by their features: Slice 4 maps this read model to
Feature 4's `CatalogResponse`, while Feature 5 owns its dish-search result
contract. Promotion is a separate explicit action; a failed/rejected import
leaves the previous snapshot active.

## Files it may touch

- Read-only source inputs: `recipe-data/IndianFoodDatasetCSV.csv`,
  `recipe-data/recipe_project/recipes_with_nutrients.csv`,
  `recipe-data/recipe_project/recipes_with_calories.csv`,
  `recipe-data/recipe_project/recipe_ingredients_grams.csv`,
  `recipe-data/recipe_project/ingredient_nutrients.csv`, and
  `recipe-data/recipe_project/kcal_cache.json`.
- Import-run manifest and snapshot importer under logical
  `src/fridge_to_fork/recipe_data/importer/`.
- Snapshot pointer and staging/promotion boundary under logical
  `src/fridge_to_fork/recipe_data/snapshots/`.
- Internal read-model/repository under the Feature 8 package; do not expose
  persistence rows as consumer contracts.
- Quality-report generator under logical
  `src/fridge_to_fork/recipe_data/quality/`.
- Schema migration for `ImportRun`, `DataSnapshot`, and the active pointer.
- Unit/integration tests under `tests/recipe_data/`.
- Readable report output under
  `recipe-data/reports/<snapshot-version>/` (generated, not source input).

The package boundaries are implemented under the approved
`src/fridge_to_fork/` and `tests/` roots: `importer/` (`models.py`,
`inputs.py`, `source_validation.py`, `nutrition_validation.py`,
`ingredient_validation.py`, `validation.py`, `stage_import`), `snapshots/`
(`staging.py`, `repository.py`, `promotion.py`), `quality/` (`reporting.py`),
and `schema.py` for the snapshot tables.

## Implementation notes

- No new dependency or service was added. Because the shared runtime has no
  migration framework yet, `recipe_data/schema.py` applies idempotent DDL in
  the same transaction as snapshot operations; unqualified table names honor
  PostgreSQL `search_path` for isolated test schemas.
- Persistence tables are `import_run`, `data_snapshot`,
  `active_snapshot_pointer` (single `active` slot), `snapshot_recipe`,
  `snapshot_ingredient_line`, `snapshot_recipe_nutrition`, and
  `snapshot_ingredient_nutrition`. The internal read model is exposed through
  `snapshots` read helpers returning typed records; Slice 4 maps these to
  Feature 4's existing `CatalogResponse` without exposing persistence rows.
- Reports are written atomically as `quality-report.json`,
  `quality-report.md`, and `import-manifest.json` under
  `<report_root>/<snapshot-version>/`; input files are read-only and hashed.
- A matched nutrient row starts `pending_review`, a rule starts `rule`, and a
  blank/error mapping is `unmatched`. Import never auto-approves mappings;
  only a future reviewed registry/alias rule can promote one to `approved`.
- `stage_import` records both validated and rejected runs and never changes the
  active pointer. `promote_snapshot` atomically verifies run/count completeness,
  marks the run/snapshot promoted, and swaps the single active pointer.
- Validating the current local bundle (without writing source inputs) reports
  `rejected` because the derived calorie export and cache differ from the
  nutrient export, while retaining 6,871 source rows, reporting six blank
  `TranslatedIngredients` IDs, 131 duplicate translated-title groups, 4 unit
  outliers, 873 below-50 and 76 above-1,500 kcal/serving recipes, and mapping
  review items. This is the intended Gate 1 reconciliation signal.

## Tests — errors first

1. Missing input file/required column, malformed rows, duplicate/missing
   `Srno`, invalid servings, or encoding failure rejects the staging run with
   an actionable report.
2. A cache/export bundle with mismatched hashes, row counts, mapping versions,
   or `Srno` coverage is rejected; it must not be silently combined.
3. Source recipes missing translated ingredients are retained and reported,
   excluded from ingredient matching, and never silently treated as complete
   or guessed from untranslated text.
4. A DB failure during import leaves the prior active snapshot unchanged.
5. An incomplete/rejected `ImportRun` cannot be promoted.
6. A consistent test bundle imports to staging and displays counts,
   completeness, outliers, and mapping-review items; explicit approval
   atomically promotes the version.

## Done checklist

- [x] Gate 1 is recorded: raw recipe source, derived-input reconciliation,
  attribution, and snapshot version.
- [x] Import manifest captures hashes, transform version, counts, and report
  location.
- [x] Snapshot promotion uses one active-version pointer and is atomic.
- [x] Candidate reports include high-impact unmatched/uncertain ingredients.
- [x] The internal snapshot read model is documented; Slice 4 maps it to
  Feature 4's existing consumer contract without a duplicate schema.
- [x] Six source rows with blank `TranslatedIngredients` remain visible in the
  quality report but are excluded from ingredient matching until reviewed.
- [x] Reports are durable and visible outside the one-shot container.
- [x] No input CSV/cache is overwritten.


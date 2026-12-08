# Slice 2 — Import Snapshot and Show Quality Report

**Risk:** Highest — establishes the trusted data boundary used by every later
search.

**Depends on:** Slice 1 and Gate 1. Do not choose one of the existing CSVs as
canonical until source rights and the cache/export mismatch are reconciled.

## Behavior

An operator selects a named recipe-data snapshot, runs an import, and sees a
human-readable quality report before promotion. The importer stages the
snapshot, validates source hashes and `Srno` coverage, and reports duplicate
IDs/titles, missing fields, unit outliers, missing nutrition, and USDA mapping
quality. It also freezes the read-only recipe-candidate contract consumed by
the dish and ingredient search slices. Promotion is a separate explicit
action; a failed/rejected import leaves the previous snapshot active.

## Files it may touch

- Read-only source inputs: `recipe-data/IndianFoodDatasetCSV.csv`,
  `recipe-data/recipe_project/recipes_with_nutrients.csv`,
  `recipe-data/recipe_project/ingredient_nutrients.csv`, and
  `recipe-data/recipe_project/kcal_cache.json`.
- Import-run manifest and snapshot importer under logical
  `src/recipe_data/importer/`.
- Snapshot pointer and staging/promotion boundary under
  `src/recipe_data/snapshots/`.
- Shared read-only candidate contract under `src/catalog/contracts/`.
- Quality-report generator under `src/recipe_data/quality/`.
- Schema migration for `ImportRun`, `DataSnapshot`, and the active pointer.
- Unit/integration tests under `tests/recipe_data/importer/`.
- Readable report output under
  `recipe-data/reports/<snapshot-version>/` (generated, not source input).

The `src/`, migration, and test locations are logical path boundaries;
Gate 0 selects exact physical names/extensions.

## Tests — errors first

1. Missing input file/required column, malformed rows, duplicate/missing
   `Srno`, invalid servings, or encoding failure rejects the staging run with
   an actionable report.
2. A cache/export bundle with mismatched hashes, row counts, mapping versions,
   or `Srno` coverage is rejected; it must not be silently combined.
3. A DB failure during import leaves the prior active snapshot unchanged.
4. An incomplete/rejected `ImportRun` cannot be promoted.
5. A consistent test bundle imports to staging and displays counts,
   completeness, outliers, and mapping-review items; explicit approval
   atomically promotes the version.

## Done checklist

- [ ] Gate 1 is recorded, including source rights and canonical bundle.
- [ ] Import manifest captures hashes, transform version, counts, and report
  location.
- [ ] Snapshot promotion uses one active-version pointer and is atomic.
- [ ] Candidate reports include high-impact unmatched/uncertain ingredients.
- [ ] The shared candidate/read contract for Slices 3 and 4 is documented and
  frozen for their parallel implementations.
- [ ] Reports are durable and visible outside the one-shot container.
- [ ] No input CSV/cache is overwritten.


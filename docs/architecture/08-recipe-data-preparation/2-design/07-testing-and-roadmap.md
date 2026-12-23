# Testing Strategy and Development Roadmap

This is a future verification plan; no tests or application code are created
by this design-document task.

## Testing strategy

### Unit tests

- CSV field mapping, translated-column selection, and stable `Srno` identity.
- Ingredient splitting with commas/parentheses, fractions, ranges, aliases,
  Unicode fractions, unit conversion, and unsupported units.
- `ok`, `assumed`, `default_density`, `zero`, `missing_piece`,
  `missing_unit`, and `unparsed` status behavior.
- USDA nutrient extraction by nutrient number/name and unit conversion.
- Match scoring, penalties, alias handling, low-score/no-match behavior, and
  prevention of a low-quality match qualifying as hard nutrition data.
- Recipe totals, serving division, missing-vs-zero semantics, and quality
  state.
- Main/optional role validation and uncertain-review state.
- Constraint parsing for explicit goals, bounds, and ranges; ambiguous input
  prompts clarification.

### Data-contract and integration tests

- Source and output schemas match the approved data contract.
- Duplicate/missing `Srno`, invalid servings, malformed rows, encoding issues,
  and schema drift are rejected or reported.
- Staging import is idempotent; failed validation cannot replace the active
  snapshot.
- A mixed/stale source, cache, or derived-export bundle is rejected before
  promotion; matching hashes/lineage and `Srno` coverage pass.
- A snapshot promotion is atomic and rollback preserves the prior version;
  review reports are written to the declared durable report location.
- Background enrichment writes a versioned overlay and never mutates the base
  snapshot.
- Ingredient lookup cache retains FDC ID, matched description, data type,
  query, score, and nutrient units.
- Background-job idempotency, concurrent claims, lease expiry/stale-job
  recovery, retry/backoff, rate limits, interruption/resume, and provider
  error handling.
- A stale worker holding an old lease generation cannot commit after another
  worker has reclaimed the job.
- Concurrent `data-prep` and worker requests share the USDA quota limiter;
  refresh mode previews expected calls before sending any.
- A lower-quality lookup cannot overwrite an approved mapping or overlay.
- USDA candidates stay pending until approved; score-only candidates cannot
  qualify for hard nutrition matches.
- Mixed/stale ingredient cache and recipe exports fail lineage validation.
- USDA tests use fixtures/mocks or an approved sandbox; no routine test makes
  live USDA calls.

### Search/workflow tests

- Feature 4 contract tests verify ingredient-match ranking and missing-item
  details against Feature 8's canonical terms and prepared role data.
- Feature 8 tests verify role, cuisine, snapshot, and preference evidence are
  returned without Feature 8 computing ingredient-fit rank.
- Feature 8's `query_ingredient_candidates` response validates against the
  `CatalogResponse` type from Feature 4, including stale, no-match, and
  unavailable outcomes.
- Nutrition is ignored for filtering/ranking when not explicitly requested;
  it may be displayed as optional, estimated information.
- Hard limits run only against quality-approved nutrition values; calculated-
  but-estimated calories never satisfy a strict calorie limit (F3-D23), and no
  flagged near-miss is labeled a match.
- Soft goals rank after hard constraints and ingredient-match quality.
- Dish-name fuzzy candidates are shown for user selection; web fallback runs
  only when no plausible local result exists.
- Web results without valid URL, ingredients, quantities, or instructions
  cannot be treated as reliable matches.
- Web extraction rejects non-HTTPS/private/reserved destinations, redirects
  into private networks, oversized responses, and timeouts.
- Prompt-injection text embedded in a recipe cannot select tools, alter
  ranking, expose conversation data, or override trusted instructions; model
  output is constrained to application-provided candidate IDs/fields.
- Web content is not persistently cached without recorded source permission;
  permitted cache records obey expiry/deletion.
- When exact nutrition matches are absent, the nearest candidate states the
  unmet target. Calculated web nutrition is labelled estimated; inadequate
  data produces “cannot reliably compare.”
- The active conversation is respected by the application; recipe data
  searches do not create cross-thread memory.

### Docker/browser E2E

1. Import a test snapshot and see a quality report before promotion.
2. Reject a bad snapshot and verify the prior active snapshot remains in use;
   approve a valid snapshot explicitly.
3. Verify tests use a separate disposable test database/schema on the shared
   DB service and cannot mutate the active catalog or its volume.
4. Search the local catalog by named dish and select among similar candidates.
5. Search using available main ingredients and see full/partial matches.
6. Apply an explicit nutrition bound and verify incomplete/flagged rows are
   excluded from hard matches.
7. Trigger a missing-nutrition job and verify the request returns without
   blocking; a later request sees only a quality-approved overlay.
8. Exercise web fallback, source tagging, extraction rejection, and allowed
   caching.
9. Verify an attempted refresh preview, failed-import report, explicit
   promotion, and pointer-based rollback.
10. Simulate DB, USDA quota, USDA timeout, lease expiry, private redirect, and
    web-provider failures.

Use Feature 1's approved Docker test profile and test doubles. Do not use
production API keys or destructively test source datasets. The exact focused
and full commands are recorded in Feature 1 Gate 0.

## Development roadmap (proposal)

Feature 1's shared Docker/app/database skeleton is a prerequisite; do not
rebuild it here if it already exists.

1. **Reconcile and lock the source snapshot:** reconcile
   `kcal_cache.json`, `ingredient_nutrients.csv`, and
   `recipes_with_nutrients.csv`; fix/prohibit unexplained deltas; record source
   hashes and transformation version.
2. **Data import and visible quality report:** load a staging snapshot, report
   row counts, duplicates, missing values, outliers, and coverage; promote only
   after owner-approved gates pass.
3. **Ingredient and cuisine read contracts:** expose canonical ingredient
   resolution, prepared role data, supported cuisines, and snapshot version to
   Feature 4. Feature 4 owns user-to-recipe ingredient comparison and ranking.
4. **USDA mapping and nutrition aggregates:** preserve FDC provenance, improve
   high-impact matches, calculate recipe totals/per-serving values, and
   distinguish unknown from zero.
5. **Main/optional ingredient classification:** create one saved
   recipe-ingredient role classification with confidence and review state.
6. **Local search integration:** deliver a visible dish-name and main-
   ingredient search using deterministic matching, ranking, and data-quality
   gates.
7. **Nutrition-aware search and background enrichment:** support explicit
   numeric/qualitative requests, near-miss messaging, and non-blocking missing
   nutrition jobs.
8. **Web fallback and permitted cache:** add structured extraction, source
   tagging, estimated nutrition only with adequate data, and cache policy.

Order can change only after dependencies and risk are reviewed. Before
implementation, split these roadmap items into numbered vertical slice docs
under this feature's `4-build/`.

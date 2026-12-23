# Recipe Data Preparation — Discovery Notes

**Date:** 2026-12-08  
**Status:** Discovery; planning/design is not yet approved for implementation.  
**Scope:** Prepare and use the local recipe and USDA-derived nutrition data for
Recipe Agent searches, including ingredient-based and nutrition-constrained
requests, with dish-name web fallback only when no plausible local dish
candidate exists. A preference-only miss does not trigger web fallback.

## Problem and intended outcome

The project has an Indian-food recipe dataset and a local preparation pipeline
that parses ingredient quantities, looks up USDA FoodData Central nutrient
values, and exports recipe-level nutrition. The Recipe Agent should use these
prepared datasets as its normal search source. It should use nutrition in
search only when a user asks for it. If no reliable local match exists, it may
search the web and clearly identify web-sourced or estimated results.

Search, filtering, matching, and ranking remain application/data operations;
the LLM should interpret the free-form request and explain results, not invent
nutrition values, matches, or links.

## Owner-confirmed behavior

### Input and intent

- Accept a free-form prompt that can combine a dish name, ingredients, and
  optional nutrition criteria.
- Ask a clarification when the prompt's intent is ambiguous.
- An ingredient list normally means ingredients the user has. The user wants
  recipes where those ingredients are **main ingredients**, not merely
  incidental ingredients.
- Classify each recipe's ingredients once as main/optional, save the
  classification, and flag uncertain classifications for review.
- Show recipes matching all requested main ingredients first. If there are too
  few, offer clearly identified partial matches and show what each recipe
  uses or misses.

### Nutrition behavior

- Do not filter or rank on nutrition unless the user asks for it. Nutrition
  may still be shown as optional information in an ordinary search, clearly
  described as estimated.
- Support explicit numeric goals, upper/lower limits, and ranges. Clarify
  ambiguous numeric requests.
- Apply hard limits before ranking. Then rank full main-ingredient matches
  before partial matches, and apply requested soft nutrition goals to order
  remaining results.
- Incomplete, flagged, assumed, or uncertain nutrition data must not count as
  a hard-target match. A near-miss may be shown only with the unmet limit
  clearly stated.
- If an exact numeric target is not found, show the closest result and say
  there was no exact match.
- Do not include allergy or health-condition filtering in this project scope.

### Local search and web fallback

- Use the prepared local datasets for normal searches.
- If no reliable local match exists, search the web.
- For dish-name searches, show plausible local fuzzy matches as candidates;
  let the user choose rather than silently selecting one. Use web fallback if
  there is no plausible local candidate.
- Search broadly, but accept a web result as a recipe only if its source URL,
  ingredients, quantities, and instructions can be extracted.
- Mark web recipes “From the web.” Cache them separately only when source
  terms permit, retaining the source URL and fetch date.
- For a nutrition request, use the USDA-backed code to estimate nutrition for
  a web recipe only when ingredient quantities and data coverage are adequate.
  Label the result as estimated. If the data is inadequate, say nutrition
  cannot be reliably compared.

### USDA API and refresh behavior

- Use saved datasets for normal user searches; do not call USDA synchronously
  for every search.
- If a requested recipe lacks nutrition, a background lookup may use the
  existing USDA code when enough ingredient data is available. Cache the
  result for future searches.
- Refresh existing USDA matches only through a deliberate, reviewed data
  preparation run, not an automatic schedule.

## Current folder inventory

The inspected folder is `recipe-data/`. `.env` is present but was not read.
The local `.venv` and `__pycache__` are development artifacts, not product
datasets.

| File | Observed role |
|---|---|
| `IndianFoodDatasetCSV.csv` | Source recipe collection: 6,871 rows, 15 columns, including original and translated recipe text. |
| `ingredient_grams.py` | Parses ingredient lines, quantities, units, densities, and piece weights into gram estimates and status labels. |
| `usda_calories.py` | Earlier calorie-only FoodData Central lookup and recipe-total implementation. |
| `usda_nutrition.py` | Extended per-ingredient FoodData Central lookup for calories, macros, minerals, and vitamins; caches matches and aggregates recipe totals. |
| `recipe_with_calories.ipynb` | First preparation workflow: choose translated text, remove recipes without translated ingredients, estimate grams, look up calories, export calorie dataset. |
| `recipe_nutrients.ipynb` | Second workflow: rebuild grams, backfill USDA nutrients, compute per-recipe totals/per-serving values, export fuller datasets. |
| `Column Description.txt` / `.pdf` | Description of the 49-column `recipes_with_nutrients.csv` output. |
| `recipe_agent_overview.md` | Project behavior and planned use of recipes and nutrition. |
| `recipe_project/recipes_with_calories.csv` | Intermediate recipe output: 6,865 rows × 16 columns. |
| `recipe_project/recipes_with_nutrients.csv` | Expanded recipe output: 6,865 rows × 49 columns; likely the intended recipe catalog candidate. |
| `recipe_project/recipe_ingredients_grams.csv` | Ingredient-line output: 82,402 rows × 9 columns, including raw text, normalized name, quantity, grams, and conversion status. |
| `recipe_project/ingredient_nutrients.csv` | Ingredient-level USDA match/nutrient table: 1,126 rows × 24 columns, with source description, data type, score, query, and FDC ID. |
| `recipe_project/kcal_cache.json` | Saved lookup cache, currently 1,126 entries. |
| `recipe_project/check.ipynb` | Confirms the expanded dataset shape; it is not a comprehensive validation suite. |

No local USDA bulk-data dump was found among the inspected files. The scripts
query the USDA FoodData Central API and save selected per-ingredient results.

## Observed pipeline

1. Read the source CSV with Python's tolerant CSV reader and track unreadable
   lines. The saved notebook output reports 6,871 rows and zero skipped lines.
2. Replace original recipe name, ingredient, and instruction fields with their
   translated counterparts. Drop six rows whose translated ingredient field
   is missing, leaving 6,865 recipes.
3. Split recipe ingredient text into lines. Parse quantities, units, aliases,
   synonyms, and notes; estimate grams using direct conversions, hand-curated
   density/piece tables, and defaults for unspecified quantities.
4. Query USDA FoodData Central by normalized ingredient name, prefer reference
   data types where possible, select a match using token/string similarity
   plus heuristics, and cache the match and nutrient values.
5. Compute recipe totals as ingredient grams × nutrient per 100 g ÷ 100, then
   divide by servings. Export per-serving and whole-recipe values and
   completeness/review flags.

## Data-quality evidence and risks

### Ingredient weights

Observed in the saved `recipe_ingredients_grams.csv`:

- 62,662 lines (`76.0%`) are `ok`.
- 8,213 (`10.0%`) are `zero`.
- 6,796 (`8.2%`) are `missing_piece`.
- 3,677 (`4.5%`) are `assumed`.
- 1,052 (`1.3%`) use `default_density`.
- 2 are `missing_unit`.
- 1,205 of 6,865 recipes have at least one `missing_piece`, `missing_unit`, or
  `unparsed` line.

The final recipe table does not preserve a recipe-level count of assumed or
default-density weights. The code counts `assumed` internally, but does not
include that count in the final recipe export.

### Nutrition completeness and plausibility

In the current `recipes_with_nutrients.csv`:

- `calories_complete=True`: 3,589 recipes; `False`: 3,276.
- 873 recipes are flagged very low (<50 kcal/serving), 76 very high
  (>1,500 kcal/serving).
- `macro_check`: 5,647 `ok`, 345 `mismatch - review`, and 873 blank/not
  applicable.
- The maximum saved values include 197,201 kcal/serving and 32,101 g
  protein/serving.

The flag is not a general validation or accuracy guarantee. In the code,
`calories_complete` means no detected missing ingredient weight or calorie
value; it does not reject assumed weights, default densities, uncertain USDA
matches, or extreme quantities. Missing nutrient amounts are filled with zero
during aggregation, so a zero in the final table can mean “no value was
available,” not “the ingredient contains none.” `macro_check` compares
calories with 4P+4C+9F and can pass an implausibly large recipe when its
macros scale similarly.

### Concrete quantity and match anomalies

The saved data contains examples that demonstrate why completeness alone
cannot establish reliability:

- *Hirve Kalvan*: `200 liter Coconut milk` is converted to 200,000 g and
  197,201 kcal/serving, while `calories_complete=True`.
- *Tandoori Chicken Curry*: `750 Kg Chicken` is converted to 750,000 g and
  178,555 kcal/serving.
- *Watermelon Cranberry Mocktail*: `250 kg Watermelon` is converted to
  250,000 g and 18,772 kcal/serving.
- USDA matches can be semantically wrong despite passing the score threshold:
  examples observed include green chilli → green peas, fresh cream → spearmint,
  bay leaves → taro leaves, peppercorns → black beans, and fennel seeds →
  fennel bulb.
- A pickle recipe's “red chilli powder” mapped to a USDA item with
  7,500 kcal/100 g; mustard seeds mapped to mustard greens.

The matcher score is a heuristic, not a probability or calibrated confidence;
it can exceed 1.0 because bonuses are added to the similarity score.

### Output/cache synchronization

The calorie-only and nutrient datasets share 6,865 recipe IDs, but 2,570
calorie-per-serving values differ between the two exports. The median
absolute difference is 0; the 95th percentile is 60 kcal and the maximum is
166,000 kcal. Treat the calorie-only CSV as an earlier intermediate, not as a
numerically interchangeable copy of the nutrition CSV.

The nutrition notebook records a `KeyboardInterrupt` while retrying 156
unmatched ingredient names. The interrupted function's `finally` block saves
the cache, but the notebook assignment to the in-memory nutrient table would
not complete. In the current files, the cache has 147 unmatched entries and
3 errors, while `ingredient_nutrients.csv` still has 156 missing calorie
matches and 7 errors. Nine cache lookups appear to have been updated without
being reflected in the exported ingredient table or recipe table.

The saved notebook outputs also reference `C:\Users\user\Desktop\agent`,
whereas the files now live under this repository's `recipe-data/`. The data
files were last modified in October 2026; verify their lineage before treating
them as the current canonical snapshot.

## Working assumptions for Feature 8

- Use `IndianFoodDatasetCSV.csv` as the authoritative recipe source and `Srno`
  as the stable key because 131 translated-title groups (262 rows) are
  duplicated in the current source; `RecipeName` alone is not assumed unique.
- Treat `recipes_with_nutrients.csv`, `recipes_with_calories.csv`,
  `recipe_ingredients_grams.csv`, `ingredient_nutrients.csv`, and
  `kcal_cache.json` as derived/candidate inputs that require lineage
  reconciliation and quality review. Keep all current files read-only; generate
  rebuilt snapshots as separate versioned outputs.
- Treat all current nutrition values as estimates. Only records that pass
  approved completeness, quantity, and match-quality gates can satisfy hard
  numeric targets.
- Keep USDA calls out of the synchronous search path. On-demand missing-value
  enrichment is background work and must be cached before reuse.
- Keep main/optional ingredient classification separate from the current
  quantity parser; save the classification and surface uncertain cases for
  review.

## Owner confirmation — 2026-12-23

The existing recipe dataset may be used and retained in this project for the
local demo. This does not establish public redistribution rights; preserve
source attribution and do not distribute the dataset outside the project
without confirming its license.

The owner also confirmed `IndianFoodDatasetCSV.csv` as the authoritative recipe
source for the demo. Derived nutrition exports and caches are not authoritative
until reconciled and quality-gated.

The six source rows without `TranslatedIngredients` are retained in the source
and reported for review; they are excluded from ingredient matching until a
translation or other approved ingredient representation exists. Do not guess
their meaning from the untranslated text.

## Open discovery items for design

1. Define measurable “enough data” and reliability criteria for hard nutrition
   matching, including missing weights, assumed/default conversions, and USDA
   match quality.
2. Reconcile `kcal_cache.json`, `ingredient_nutrients.csv`, and
   `recipes_with_nutrients.csv` after interrupted enrichment; establish one
   reproducible export procedure.
3. Review quantity outliers and incorrect/high-impact USDA matches, starting
   with ingredients that account for the most total grams.
4. Decide how main/optional classifications are generated, confidence-scored,
   reviewed, and versioned.
5. Record source attribution and confirm public redistribution rights before
   any distribution beyond this local demo; decide USDA API and web-source
   caching/attribution requirements before enabling those providers.
6. Define fuzzy dish-name “plausible match” evaluation and the threshold for
   using web fallback.

No application code, tests, or data files were changed during this inspection.

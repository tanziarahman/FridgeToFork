# Testing Strategy

Tests follow the project error-first rule and run inside Docker after the
shared runtime is selected. No test framework or command is assumed here.

## Unit tests

- Detail assembly preserves record order for ingredients and steps.
- Nutrition display keeps `KNOWN` / `ESTIMATED` / `UNAVAILABLE` distinct and
  never renders unavailable as 0.
- You have / You need split: missing required items only in `need`; optional
  items marked Optional and never in `need`; dish path has no split.
- Substitution lookup returns curated suggestions or an explicit none.
- Related-content capping/validation: at most two per type, invalid URLs
  dropped, model-authored links impossible by construction.

## Contract tests

- Feature 6 → Feature 1 → Feature 7 selection-handle resolution, including
  source/snapshot binding and foreign-conversation rejection.
- Feature 8 read model: local snapshot record, permitted-cache record, and
  transient reference validity/expiry.
- Nutrition status vocabulary between Feature 8 and the detail view.
- Web tools (`find_articles`, `find_videos`, `suggest_substitute`) return
  bounded, validated shapes; failures stay distinct from empty results.

## Component/integration tests

Use the isolated test database and fakes for identity, catalogue, and web
tools:

- Valid local selection opens exactly its own record (title, times, servings,
  ingredients with quantities, steps, nutrition statuses).
- Ingredient path shows correct You have / You need; dish path shows a plain
  ingredient list.
- Tapping a needed ingredient shows tool substitutes or "none available".
- Valid web selection opens with **From the web** tag and source link;
  expired transient or unavailable cache returns to preserved results.
- Stale/foreign/mismatched selections open nothing.
- Learn more appears only with valid tool links (≤2 + ≤2) and its failure
  never breaks the core page.

## Browser journeys

1. Ingredient search → select result → verify summary, You have / You need,
   steps, nutrition statuses, and a substitution lookup.
2. Dish search → select local result → verify plain ingredient list and steps.
3. Dish search → select web result → verify **From the web** tag and source.
4. Return from detail to the preserved result list (both paths).
5. Expired/stale selection → clear message, results intact.

## Highest-risk cases

- Opening the wrong recipe, or a local record under a web label (or vice versa).
- Presenting estimated/missing nutrition as exact.
- Invented links or substitutes.
- A detail failure that discards the user's result list.

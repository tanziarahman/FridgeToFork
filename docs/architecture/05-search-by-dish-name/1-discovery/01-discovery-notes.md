# Feature 5: Search by Dish Name — Discovery Notes

## Status

Initial owner-confirmed discovery from the Feature 5 grilling session. This
records scope and behavior; it is not an approved architecture, implementation
plan, or authorization to write application code or tests.

## Goal

Let a user request a specific dish, find a plausible match in the local recipe
catalogue, and use web fallback when local search has no plausible match.

## Agreed behavior

- Start with a fuzzy search of the local recipe catalogue.
- Treat a weak local candidate as no plausible match and trigger web search.
  The exact local-match threshold remains open.
- Reject web pages that do not yield a reliably extracted recipe; do not present
  an incomplete extraction as a usable recipe.
- Require the Feature 8 web-recipe contract's source URL, ingredients,
  quantities, and instructions before treating an extraction as a recipe;
  additional quality/confidence thresholds remain open.
- Cache web recipe content only when the source permits it. Otherwise, any
  display is transient and must not imply the recipe was saved.
- If neither local search nor web search produces a reliable recipe, suggest
  only similar dishes that actually exist in the local catalogue.
- The Recipe-name path has no cuisine selector, per Feature 2 discovery.
- Preference filtering belongs to Feature 3; result cards and selection belong
  to Feature 6.

## Open questions

1. What local fuzzy-match threshold makes a candidate “plausible” enough to
   avoid web fallback? Coordinate with Feature 8's matching evaluation.
2. Which web search and recipe-extraction provider is acceptable, including
   quotas, terms, retention, cost, and data handling?
3. What exact recipe fields and quality checks are required for an extraction
   to count as reliable?
4. How must source permission to cache be established and recorded? What
   expiry, attribution, refresh, and deletion rules apply?
5. What typed request/result/error contract will Feature 1's web tools and
   Feature 8's web-recipe boundary expose to Feature 5?
6. What per-request provider caps, timeouts, retries, usage metrics, and cost
   alerts are required before enabling web fallback?
7. How should the result flow expose local versus web-sourced candidates and
   their source attribution? Coordinate the presentation details with Feature 6.

## Dependencies and constraints

- Reuse the existing Feature 1/Feature 8 web-tool and web-recipe boundaries;
  do not introduce a second provider integration or cache.
- Feature 1 owns web-search/extraction orchestration. Feature 8 validates
  extracted recipe fields and owns permitted persistence; Feature 5 consumes
  the validated result through those existing boundaries.
- Keep local and web recipes distinguishable, and label web-sourced recipes
  **From the web**.
- Web extraction must be treated as untrusted input and validated before it is
  returned as a recipe.
- Feature 8 already tracks fuzzy-match evaluation, web provider selection,
  cache permission, and provider budgets as open decisions; Feature 5 must
  coordinate rather than duplicate those decisions.
- Design, review, remaining owner decisions, and a build plan are still
  required before implementation. The shared runtime is approved.

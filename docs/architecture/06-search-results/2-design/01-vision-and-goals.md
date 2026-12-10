# Vision and Goals

## Vision

Make it easy to compare recipe candidates from the ingredient and dish-name
paths, understand why a result may fit, and open the chosen recipe.

## Goals

- Show up to three reliable candidates initially; show fewer rather than filling
  the screen with weak matches.
- Show uncertain matches, local near-misses, and similar-dish suggestions in a
  separate **Other possibilities** section after reliable results; do not count
  them toward the top three.
- Preserve the ranking returned by Features 4/5; Feature 6 does not rerank.
- Clearly separate local candidates from web-sourced candidates and label web
  results **From the web**.
- Display the existing flowchart's baseline fields as the starting proposal:
  image, recipe name, cooking time, calorie value/status, and whether required
  ingredients are all present or how many are missing.
- Label estimated calories as estimated and missing calories as unavailable;
  never imply unknown is zero.
- Allow the user to request more candidates and select one for Feature 7.

## Non-goals

- Ingredient/dish matching, ranking, filtering, or web fallback; Features 4/5
  own those responsibilities.
- Capturing or evaluating preferences; Feature 3 owns preference policy and
  Features 4/5 return any supported match status.
- Recipe detail data, substitutions, articles, and videos; Feature 7 and later
  features own them.
- Persisting a second copy of search results or introducing a result service,
  database, cache, or worker.

## Anti-goals

- Do not replace or sort the search modules' ranking in the presentation layer.
- Do not pad the list with weak candidates.
- Do not mix local and web provenance or fabricate recipe/image/source data.
- Do not display estimated/missing nutrition as exact numeric values.
- Do not show a preference as satisfied unless the owning search module
  returns that status.

## Success criteria

- Users can scan local and web groups on one page if Option A is approved.
- Cards preserve source, ranking, ingredient-match, and nutrition-quality
  status from upstream.
- **See more** retains existing results, appends the next page, and avoids
  duplicates.
- Selecting a candidate opens the matching Feature 7 detail record.
- No-results, pending, and stale-candidate states are distinguishable from a
  successful result list.
- Other possibilities are explicitly labeled and never mistaken for reliable
  matches.

# Feature 7: Recipe Details and Related Content — Discovery Notes

**Date:** 2026-12-13  
**Status:** Planner-written discovery. The owner asked that no questions be
asked and that Feature 7 be planned directly, like the other features. This
project will not go into production, so choices below favour a small working
demo over production hardening. This is not implementation approval.  
**Decisions:** See [`../3-decisions/01-planner-decisions.md`](../3-decisions/01-planner-decisions.md).

## Goal

Let a user who picked a recipe from the results (Feature 6) see everything
needed to cook it: summary, ingredients, steps, and per-serving nutrition —
plus, where the search context allows it, what they already have, what they
still need, substitutes for missing ingredients, and optional related content.

## Agreed behavior (from the project overview and feature inventory)

- Show the recipe name, preparation time, cooking time, servings, and calories.
- Separate ingredients into **You have** and **You need**, including quantities
  where available; give missing ingredients a substitute action.
- Show numbered cooking steps.
- Show per-serving calories, protein, carbohydrates, and fat.
- Optionally show two related articles and two YouTube videos.
- Only display links returned by the web tools; the language model must not
  invent links.
- Tag web recipes **From the web** with their source attribution.

## Planner decisions for this discovery

- **Split the detail screen by search path.** Ingredient searches carry the
  user's ingredient list into the detail page, so **You have / You need** is
  shown there. Dish-name searches have no user ingredient list, so they show a
  single **Ingredients** list instead of pretending everything is "had" or
  "needed".
- **You need means missing required/main ingredients only.** Optional
  ingredients are shown in the full ingredient list marked *Optional*; a
  missing optional ingredient is not listed as needed and gets no substitute
  button.
- **Substitutes come from a tool, not the model.** A small deterministic
  `suggest_substitute` lookup (curated table in the catalogue data) returns
  suggestions; if it has none, the page says so. The LLM may phrase text but
  never invents a substitute.
- **Nutrition is shown with its status.** Each per-serving nutrient carries a
  status (`KNOWN`, `ESTIMATED`, or `UNAVAILABLE`) supplied by Feature 8.
  Estimated values are labelled estimated; missing values read
  **Unavailable**, never 0.
- **Related content is optional garnish.** Up to 2 articles and 2 videos,
  loaded after the core recipe, only from tool results with validated links.
  If a tool fails or returns nothing, the section is simply omitted.
- **Images are reused, never fetched.** Show an image only when Feature 8
  already supplies a validated image reference; otherwise use a placeholder.

## Feature ownership and dependencies

- Feature 1 owns identity, conversation authorization, UI/orchestration, and
  resolving the opaque selection handle from Feature 6.
- Feature 8 owns the authoritative recipe record (validated local snapshot,
  or permitted web cache / validated transient extraction) and the read model
  Feature 7 displays.
- Feature 7 owns the detail flow: assembling the detail view, the
  You have / You need comparison, substitution lookup, and related-content
  calls through the existing web tools.
- Feature 4 owns ingredient matching/classification inputs; Feature 5 owns
  dish/web candidate validation; Feature 6 owns result cards and selection.
- This resolves the overlap with Feature 8's "local dish search and detail"
  slice: Feature 8 supplies the record, Feature 7 owns the detail page.

## Remaining unknowns (decided for the demo, listed for honesty)

1. The substitution table's contents — start small (common Indian-cuisine
   swaps); "no suggestion" is an acceptable answer.
2. Which web/article/video providers to wire for real — the plan uses fakes in
   tests and treats live providers as optional demo wiring.
3. Whether calculated nutrition may be labelled `KNOWN` — Feature 7 simply
   displays whatever status Feature 8 returns and never upgrades it; the
   strict-match question stays with Feature 3/8 (F3-D23).

No application code, tests, or Docker configuration were changed for this
discovery.

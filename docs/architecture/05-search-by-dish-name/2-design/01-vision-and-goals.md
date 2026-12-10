# Vision and Goals

## Vision

Let a user name a dish and receive reliable recipe candidates: local catalogue
matches first, then validated web-sourced recipes only when local results are
not plausible.

## Goals

- Search the local catalogue using a fuzzy dish-name match.
- Treat a weak local candidate as no plausible match and trigger web fallback;
  calibrate the threshold with Feature 8.
- Accept only a reliably extracted recipe with a source URL, ingredients,
  quantities, and instructions.
- Keep web-sourced candidates clearly tagged **From the web**.
- Cache web recipe content only when source terms permit it; otherwise handle
  the result transiently.
- If no reliable local or web recipe is found, suggest only similar dishes
  present in the local catalogue.
- Return structured outcomes to Feature 6 for presentation.

## Non-goals

- Ingredient-list search, cuisine selection, or ingredient comparison; these
  belong to Features 2 and 4.
- Capturing diet/nutrition preferences; Feature 3 owns that behavior. A later
  integration may pass approved preferences through the shared contract.
- Result cards, “see more,” and recipe selection; Feature 6 owns presentation.
- Recipe detail, substitutions, articles, and videos; these belong to later
  features.
- A new web provider, search service, cache, database, or agent.

## Anti-goals

- Do not let an LLM invent recipes, matches, similar dishes, or source URLs.
- Do not display incomplete web extraction as a reliable recipe.
- Do not cache source content without documented permission.
- Do not hide a weak local match by labeling it a verified match; retain it only
  as a disclosed near-miss if allowed by the Feature 8 contract.

## Success criteria

- A named dish is searched locally first.
- Web fallback occurs only when local candidates fail the approved plausible
  threshold.
- Web responses are validated before they are returned as recipes.
- Web and local candidate sources remain distinguishable.
- If no reliable candidate exists, any suggestions are actual catalogue
  recipes; otherwise, return a clear no-reliable-match outcome.

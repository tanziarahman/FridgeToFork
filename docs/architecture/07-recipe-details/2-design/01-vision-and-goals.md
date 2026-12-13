# Vision and Goals

## Vision

One tap from a result card to a complete, trustworthy recipe page that answers:
*What is this dish, what do I need, how do I cook it, and what is in it?*

## Goals

- Show the recipe name, prep time, cook time, servings, and calories, with a
  **From the web** tag and source link for web recipes.
- Show ingredients with quantities where available, and numbered steps in
  source order.
- Show per-serving calories, protein, carbohydrates, and fat — each with its
  own known/estimated/unavailable status.
- For ingredient searches, split ingredients into **You have** and **You need**
  (missing required/main ingredients), and offer substitutions for the latter.
- Optionally show up to two related articles and two videos, from tool results
  only.
- Return safely to the preserved result list when a selection is stale,
  expired, or unavailable.

## Non-goals

- Search, ranking, filtering, or preference capture (Features 2–5).
- Storing recipes, scraping pages, or fetching images (Feature 8 owns records).
- Editing, scaling, printing, or saving recipes; favourites are not planned.
- Inventing nutrition, quantities, substitutions, or links.
- Production hardening: SLOs, backups, provider SLAs, and analytics are out of
  scope for this non-production project.

## Anti-goals

- Do not present missing data as zero, an estimate as a measurement, or a web
  recipe as a local one.
- Do not let the language model author recipe content, substitutes, or URLs.
- Do not open a different recipe than the one selected, under any failure.

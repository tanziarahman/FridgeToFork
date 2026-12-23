# Feature 4: Search by Ingredients — Discovery Notes

## Status

Initial owner-confirmed discovery from the Feature 4 grilling session. This
records scope and behavior; it is not an approved architecture, implementation
plan, or authorization to write application code or tests.

## Goal

Help a user find local recipes they can make with ingredients they have. Search
is one path of the single Recipe Agent; it is not a separate agent.

## Agreed behavior

- Search the validated local recipe catalogue only. Ingredient search does not
  use web fallback; the flowchart assigns web fallback to dish-name searches.
- Feature 2 collects ingredient names and optional cuisine. Feature 4 handles
  ingredient matching; diet/nutrition preferences belong to Feature 3.
- Compare user ingredients against saved required/main ingredient labels.
  Optional ingredients do not count as required or missing.
- Have essential/optional labels prepared and saved before user searches. Do not
  call an LLM during a search to classify a recipe.
- Show complete matches first. Then show partial matches, ranking recipes with
  fewer missing required ingredients first; use more of the user's ingredients
  matched as the next ranking criterion.
- If some entered ingredients are unrecognized, search with the recognized
  ones and tell the user which were not recognized. If none are recognized,
  ask the user to correct the input instead of reporting “no matches.”
- If no recipes match the current cuisine/filter selection, ask before
  broadening it. If the user declines, keep the current filters and let them
  edit the search.
- Recipes whose required/optional labels remain uncertain may be shown
  separately with an explicit uncertainty label; do not rank them as confirmed
  matches.
- Feature 4 returns ranked candidates and missing-required-ingredient details.
  Feature 6 owns result-card presentation.

## Flowchart alignment

The current text flow in `recipe_agent_overview.md` has been updated to reflect
the owner answers above. The existing `Flow_chart.png` still shows two
out-of-date behaviors: automatic filter broadening and request-time
essential/optional classification. A repository search found no editable
source for the image, so it remains to be redrawn or replaced during design.

## Dependencies and open items

- Feature 8 remains the authority for canonical ingredients, validated recipe
  data, supported cuisine options, snapshot versions, and prepared
  essential/optional labels.
- Feature 8 still needs to settle its label-generation/review thresholds and
  cuisine eligibility/count threshold. Feature 4 must not invent these rules.
- Feature 3 owns preference capture/application; Feature 6 owns result
  presentation.
- Exact input limits depend on Feature 2; supported cuisine/version and role
  contracts depend on Feature 8/9. UI copy remains with Feature 2/6. Gate 0
  runtime and Python test layout are approved.
- Review the Mermaid workflow in `2-design/05-workflow.md` as the current
  behavior source. The existing PNG remains stale and should be replaced only
  if a maintained image is needed.
- Review and approve the draft design and numbered build plan before
  implementation.

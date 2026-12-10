# Feature 6: Search Results — Discovery Notes

## Status

Initial owner-confirmed discovery from the Feature 6 grilling session. This
records scope and behavior; it is not an approved architecture, implementation
plan, or authorization to write application code or tests.

## Goal

Present ranked recipe candidates from Features 4 and 5, show enough information
to compare them, and let the user choose one for the recipe-detail flow.

## Agreed behavior

- Show up to three reliable results initially. If fewer than three reliable
  candidates exist, show fewer; do not fill the list with weak matches.
- “See more” can include additional local matches and validated web recipes
  from dish-name searches. Keep web candidates clearly separated and tagged
  **From the web**.
- If calories are estimated, label them as estimated. If unavailable, show
  unavailable rather than a numeric value or an implied zero.
- Feature 4/5 own candidate matching and ranking; Feature 6 presents their
  returned order and source/quality status.

## Existing flow reference

The existing flowchart and feature inventory describe result cards with an
image, name, cooking time, calories, and whether all required ingredients are
available or how many are missing. Treat this as a starting reference for
design review, not as a newly confirmed full card specification.

## Dependencies and open questions

- Feature 4 returns local ingredient matches and missing-required-ingredient
  details; its ingredient path has no web fallback.
- Feature 5 returns local or validated web dish candidates and source status.
- Feature 3 owns preference capture/filtering; define how preference match or
  near-miss information is displayed after its output contract is approved.
- Decide what “See more” pages/caps mean, and whether new results append or
  replace the current list.
- Define how source, match-confidence, uncertain nutrition, no-results, and
  pending states are communicated accessibly.
- Define the contract from Feature 6 to the recipe-detail feature.
- Design, owner decisions, review, and a build plan remain to be completed
  before implementation.

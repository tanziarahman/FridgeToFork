# Options and Decision

## Context

Feature 6 presents ranked candidates from Features 4 and 5. The owner wants
local and validated web results clearly distinguished, with up to three
reliable candidates initially and a **See more** path.

Feature 1 owns the application/UI deployment, Features 4/5 own matching and
ranking, and Feature 7 owns recipe details. Feature 6 must not create another
search or data boundary.

## Options

### A. One results page with source sections — recommended

Show local candidates in a **Local** section and, when available, validated
web candidates in a separate **From the web** section. Keep the sections on one
scrollable results page and preserve each source's incoming order. Show
uncertain/near-miss/similar candidates separately under **Other possibilities**
after reliable results.

- **Benefits:** both sources remain visible at once, while their provenance is
  still clear; it fits the existing single results-screen flow.
- **Costs:** the initial result limit and **See more** behavior across sections
  must be specified.
- **Deployment:** remains inside the existing application; no new service or
  container.

### B. Separate source tabs

Show **Local** and **From the web** results in separate tabs.

- **Benefits:** compact view and a strong visual separation by source.
- **Costs:** one source can be hidden behind a tab, and users may overlook
  candidates or not know that another source has results.
- **Deployment:** remains inside the existing application; no new service or
  container.

## Decision status

Option A is the recommendation and the working assumption used in this draft.
The owner's choice is pending in F6-D04. Do not treat it as approved until the
owner answers.

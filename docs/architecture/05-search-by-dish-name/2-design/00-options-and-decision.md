# Options and Decision

## Context

The user wants one Recipe Agent with a **Recipe name** path. Search begins in
the local catalogue. If it has no plausible match, the existing web tools may
find and extract a recipe. Only a reliable extraction can be returned as a
recipe; otherwise, the user may be shown similar dishes that exist in the local
catalogue.

Feature 1 owns application and web-tool orchestration. Feature 8 owns catalogue
queries and the validated web-recipe data boundary. The modular-monolith
direction is approved; the technology stack and web provider are not selected.

## Options

### A. Reuse the existing modular monolith — selected

Feature 1 orchestrates a typed dish-search request. It asks Feature 8 for local
candidates; when none are plausible, Feature 1's existing web tools search and
extract. The structured extraction goes through Feature 8's validation and
permitted-cache boundary. Feature 6 presents the resulting candidates.

- **Benefits:** follows the approved architecture and existing module
  ownership; no second search implementation, service, or database.
- **Costs:** the Feature 1/5/8/6 contracts and ownership of failure outcomes
  must be explicit.
- **Deployment:** remains in the existing application and shared database.

### B. Create a separate dish-search service

A new service owns local fuzzy matching, web search/extraction, and web-recipe
storage.

- **Benefits:** isolates provider dependencies and could be scaled separately.
- **Costs:** duplicates or splits existing Feature 1/8 responsibilities,
  introduces another API/deployment/database boundary, and conflicts with the
  approved modular-monolith direction.

## Decision

The owner selected **Option A**. Feature 5 defines the behavior and typed
contract; it does not create a new agent, service, database, web provider, or
cache. Existing Feature 1 and Feature 8 modules retain their documented
ownership.

The exact request/result shape and local-match threshold remain open and must
be agreed with the owning features before implementation.

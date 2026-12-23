# System Architecture

## Boundaries

- **Feature 1** owns authentication, conversation authorization, application
  orchestration, and the shared runtime.
- **Feature 2** owns the ingredient-entry form and submission of a typed
  request.
- **Feature 3** owns preference values, validation, and user-approved
  relaxation behavior.
- **Feature 8** owns the active recipe snapshot, canonical ingredient
  resolution, prepared role data, cuisine options, strict/soft preference
  filtering, and candidate-level preference evidence.
- **Feature 4** owns comparison of recognized user ingredients to recipe roles,
  full/partial match classification, ranking, and missing-required details.
- **Feature 6** owns result presentation and displays Feature 4/8 classifications
  without recalculating them.
- **Feature 9** owns the essential/optional classification policy; Feature 8
  runs and stores those classifications.

Feature 4 is an in-process module in the existing modular monolith. It does not
own persistent data, call external providers, or add a container.

## Flow

```mermaid
flowchart LR
    U[User] -->|ingredient list and optional cuisine| F2[Feature 2 entry]
    F2 -->|typed request| F1[Feature 1 authorization and orchestration]
    F1 -->|request plus conversation preferences| F4[Feature 4 ingredient search]
    F4 -->|raw ingredients, cuisine, preferences, snapshot context| F8[Feature 8 catalogue and quality modules]
    F8 -->|recognized and unrecognized terms; eligible recipes, roles and evidence| F4
    F4 -->|ranked local candidates, missing items and status| F1
    F1 -->|typed result state| F6[Feature 6 results]
    F6 -->|cards and status| U
```

## Search responsibilities

1. Feature 1 authorizes the active conversation and passes its current
   preferences and search generation.
2. Feature 8 resolves user terms to canonical ingredients, validates the
   cuisine against the active snapshot, applies preference eligibility, and
   returns snapshot-bound recipe/role data plus preference evidence.
3. Feature 4 compares recognized user ingredients with each recipe's saved
   essential/optional roles. It does not infer a role or alter Feature 8's
   preference evidence.
4. Feature 4 orders confirmed full matches first. Partial matches follow,
   ordered by fewer missing required ingredients, then more of the user's
   ingredients matched. Soft-goal ordering is deferred until Feature 8's
   shared evidence contract supplies a comparable ordering signal; it must
   never outrank these ingredient-fit criteria. Uncertain-role candidates are
   returned separately as `OTHER_POSSIBILITIES`, never as confirmed matches.
5. Feature 6 displays the returned order and statuses. Pagination and selection
   use the shared Feature 6/Feature 1 contracts; Feature 4 does not issue
   client-controlled identifiers.

## Resulting no-match behavior

- No recognized user ingredients: return a correction outcome; do not call it
  a successful zero-result search.
- Some recognized ingredients: search with those and report the unrecognized
  entries.
- No local candidates for the selected cuisine: request user confirmation
  before broadening cuisine. If declined, preserve the current request.
- No candidate qualifies for a strict preference: Feature 3 owns the
  user-approved relaxation interaction. Feature 4 does not broaden preferences
  or trigger web fallback.
- Catalogue, database, or provider failure: return an unavailable/error state,
  not `NO_MATCH`.

The ingredient path is local-only. Dish-name web fallback belongs to Feature 5
and is not invoked by Feature 4.

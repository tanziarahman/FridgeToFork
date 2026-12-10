# System Architecture

## Scope and constraints

Feature 6 is the result presentation and selection boundary in the existing
Feature 1 application. It consumes ranked candidates from Features 4/5 and
passes a selected candidate reference to Feature 7. It does not own search,
ranking, recipe persistence, or provider calls.

The application stack, UI framework, test runner, ports, and exact file paths
are not selected. Diagrams show logical boundaries, not new deployments.

## Logical components

- **Feature 1 application/UI:** authenticates the user, orchestrates the search,
  obtains candidate pages, and routes selected candidates to Feature 7.
- **Feature 4 ingredient search:** returns ranked local candidates, ingredient
  availability/missing details, source/quality status, and continuation state.
- **Feature 5 dish search:** returns ranked local/web candidates, source
  attribution, quality status, and continuation state.
- **Feature 6 result view:** groups candidates by source, formats card fields,
  preserves upstream order, separates non-reliable candidates into **Other
  possibilities**, and maintains ephemeral list/paging state.
- **Feature 7 detail flow:** fetches authoritative details for the selected
  candidate using its stable ID/source/snapshot reference.
- **Shared application data store:** retains catalog, conversation, and
  permitted web-cache data through the owning features. Feature 6 adds no
  result table.
- **Test profile:** exercises the UI/contract flows using isolated data and
  fake candidate providers.

## Logical boundary view

```mermaid
flowchart LR
    U[User] -->|requests a search through an existing path| UI[Recipe Agent UI]
    UI -->|submits authorized search intent| APP[Feature 1 application orchestrator]
    APP -->|requests ingredient candidates| F4[Feature 4 search]
    APP -->|requests dish candidates| F5[Feature 5 search]
    F4 -->|returns ranked local candidates and match metadata| APP
    F5 -->|returns ranked local/web candidates and source metadata| APP
    APP -->|passes candidate page and continuation state| F6[Feature 6 result view]
    F6 -->|groups and formats cards without reranking| UI
    U -->|selects a stable candidate reference| UI
    UI -->|requests details for candidate/source/snapshot| APP
    APP -->|loads authoritative recipe details| F7[Feature 7 detail flow]
    F7 -->|reads approved local/cache data| DB[(Shared application data store)]
    F7 -->|returns details or stale/unavailable status| APP
    APP -->|returns detail outcome| UI
```

Arrows are logical calls/data flow. Features 1 and 3–7 remain modules in the
existing application deployment, not separate services.

## Result-view responsibilities

- Display at most the owner-approved initial number of reliable candidates.
  The current recommendation is three total; F6-D05 is open.
- Under recommended Option A, place local candidates in **Local** and web
  candidates in **From the web** sections. Preserve each group's upstream rank.
- Show uncertain/near-miss/similar candidates in **Other possibilities** after
  reliable results; they do not count toward the initial reliable-result cap.
- Use a continuation token/opaque page reference from Features 4/5 for **See
  more**; do not generate or infer additional matches in Feature 6.
- Format missing/unavailable fields safely. A missing image uses a neutral
  placeholder; a missing calorie value is unavailable, not zero.
- Selection sends a stable candidate/source/snapshot reference to Feature 7.

## Runtime/container view

Feature 6 adds no independent container:

1. **`app` — shared application container:** Feature 1 orchestration and UI,
   result view, and existing Feature 4/5/7 modules.
2. **`db` — shared application database:** existing catalog, conversation, and
   permitted-cache data; no Feature 6 result database.
3. **`test` — test profile/container:** focused/full tests against disposable
   data and fake candidate/detail boundaries.
4. **User browser:** client runtime, not a Docker container.
5. **Managed identity provider:** external Feature 1 dependency; no Feature 6
   container.

Exact images, ports, environment variables, health checks, and volumes follow
Feature 1's selected Docker contract; see
[Docker runtime](09-docker-runtime.md).

## Failure behavior

- Upstream candidate-provider failure is not displayed as an empty successful
  list.
- A pagination failure retains the already displayed results.
- A stale/unavailable candidate does not open unrelated or wrong-source
  details.
- Feature 6 never fabricates a candidate to fill the list.

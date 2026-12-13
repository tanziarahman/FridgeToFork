# Boundary Workflows

## 1. Open a local recipe detail

```mermaid
sequenceDiagram
    actor User
    participant UI as Feature 1 UI
    participant App as Feature 1 orchestrator
    participant F7 as Feature 7 detail flow
    participant F8 as Feature 8 recipe read model
    participant DB as Shared application database

    User->>UI: Select a local result card
    UI->>App: Send opaque selection handle
    App->>App: Reauthorize account and conversation
    App->>App: Resolve handle to recipe ID and snapshot version
    App->>F7: Request detail for resolved local recipe
    F7->>F8: Read recipe record by ID within pinned snapshot
    F8->>DB: Read recipe, ingredients, steps, nutrition status
    DB-->>F8: Return record or unavailable status
    F8-->>F7: Return authoritative record; never card text
    F7-->>App: Return typed detail view
    App-->>UI: Render detail page
    UI-->>User: Show summary, ingredients, steps, nutrition
```

## 2. Compare ingredients and offer substitutions

```mermaid
sequenceDiagram
    actor User
    participant UI as Feature 1 UI
    participant App as Feature 1 orchestrator
    participant F7 as Feature 7 detail flow
    participant F8 as Feature 8 recipe read model
    participant SUB as suggest_substitute tool

    App->>F7: Request detail with bound user-ingredient context
    F7->>F8: Read record ingredients and required/optional flags
    F8-->>F7: Return ingredient lines with flags
    F7->>F7: Split into You have and missing-required You need
    F7-->>App: Return detail with comparison, optional items marked
    App-->>UI: Render You have and You need lists
    User->>UI: Tap substitute for a needed ingredient
    UI->>App: Send ingredient reference within current detail
    App->>F7: Request substitution for resolved ingredient
    F7->>SUB: Look up curated substitutes
    SUB-->>F7: Return suggestions or none
    F7-->>App: Return suggestions with note or none available
    App-->>UI: Show suggestions under the ingredient
    UI-->>User: Show tool-backed substitutes only
```

## 3. Open a web recipe detail

```mermaid
sequenceDiagram
    actor User
    participant UI as Feature 1 UI
    participant App as Feature 1 orchestrator
    participant F7 as Feature 7 detail flow
    participant F8 as Feature 8 web-recipe boundary
    participant DB as Shared application database

    User->>UI: Select a From the web result card
    UI->>App: Send opaque selection handle
    App->>App: Reauthorize account and conversation
    App->>App: Resolve handle to cache or transient reference
    App->>F7: Request detail for resolved web recipe
    F7->>F8: Resolve permitted-cache or transient reference
    F8->>DB: Read permitted cache entry or check transient validity
    DB-->>F8: Return record, expired, or unavailable status
    alt Record available and permitted
        F8-->>F7: Return validated record with source URL
        F7-->>App: Return detail tagged From the web
        App-->>UI: Render web detail with source attribution
    else Transient expired or cache unavailable
        F8-->>F7: Return bounded unavailable outcome
        F7-->>App: Return return-to-results outcome
        App-->>UI: Preserve result list and show clear message
    end
    UI-->>User: Show web recipe or preserved results
```

## 4. Load related content

```mermaid
sequenceDiagram
    actor User
    participant UI as Feature 1 UI
    participant App as Feature 1 orchestrator
    participant F7 as Feature 7 detail flow
    participant WEB as Feature 1 web tools

    App-->>UI: Render core recipe detail
    UI-->>User: Show recipe; load Learn more in background
    App->>F7: Request related content for displayed recipe
    F7->>WEB: Find related articles and videos
    WEB-->>F7: Return tool links or bounded failure
    alt Valid links returned
        F7->>F7: Validate URLs and cap at two per type
        F7-->>App: Return article and video links
        App-->>UI: Append Learn more section
    else Failure, empty, or invalid links
        F7-->>App: Return no related content
        App-->>UI: Omit Learn more; core recipe unaffected
    end
    UI-->>User: Optionally show tool-backed links only
```

## 5. Stored data and failures

- Feature 7 stores nothing: no detail cache, favourites, or result copies.
- A stale, expired, foreign, or source-mismatched selection opens nothing;
  Feature 1 preserves the result list and shows a clear message.
- A data-store failure is a bounded error, never an empty or wrong recipe.
- Related-content failure never fails the core detail page.

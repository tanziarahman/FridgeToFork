# Boundary Workflows

## 1. Ingredient chain (typed or free-form)

```mermaid
sequenceDiagram
    actor User
    participant UI as Feature 1 UI
    participant APP as Feature 1 orchestrator
    participant LLM as LLM provider or fake
    participant REG as Feature 10 tool registry
    participant F4 as Features 4/8 ingredient search

    User->>UI: Submit ingredients with optional cuisine and preferences
    UI->>APP: Send request envelope and typed or free-form input
    alt Free-form input
        APP->>LLM: Send bounded conversation-scoped context
        LLM-->>APP: Return structured intent proposal
        APP->>APP: Validate intent or ask clarification
    else Typed input
        APP->>APP: Validate typed intent directly; no model call
    end
    APP->>REG: Dispatch find_by_ingredients with validated arguments
    REG->>F4: Execute search against pinned snapshot
    F4-->>REG: Return ranked candidates or bounded no-match/failure
    REG-->>APP: Return typed ToolResult with provenance
    APP->>LLM: Send validated tool output for phrasing
    LLM-->>APP: Return explanation using only tool data
    APP-->>UI: Persist messages and render results
    UI-->>User: Show tool-backed results and explanation
```

## 2. Dish chain with the single web-fallback trigger

```mermaid
sequenceDiagram
    actor User
    participant UI as Feature 1 UI
    participant APP as Feature 1 orchestrator
    participant REG as Feature 10 tool registry
    participant F5 as Features 5/8 dish and web boundary
    participant WEB as Feature 1 web tools

    User->>UI: Submit a dish name
    UI->>APP: Send request envelope and validated dish intent
    APP->>REG: Dispatch find_by_dish
    REG->>F5: Search local catalogue in pinned snapshot
    F5-->>REG: Return candidates or no-plausible-local status
    alt Plausible local match
        REG-->>APP: Return local candidates; no web call
    else Genuine local miss only
        APP->>APP: Admit under existing provider budget controls
        APP->>REG: Dispatch find_recipe_web
        REG->>WEB: Search and extract a web recipe
        WEB-->>F5: Return extraction for validation
        F5-->>REG: Return validated web candidate or bounded failure
        REG-->>APP: Return web outcome with source attribution
    end
    APP-->>UI: Render results or bounded failure state
    UI-->>User: Show local or From the web results
```

A preference-only no-match is not a genuine local miss and never reaches
`find_recipe_web` (Features 3/5).

## 3. Detail, comparison, and related content

```mermaid
sequenceDiagram
    actor User
    participant UI as Feature 1 UI
    participant APP as Feature 1 orchestrator
    participant REG as Feature 10 tool registry
    participant F7 as Features 7/9 detail and labels
    participant WEB as Feature 1 web tools

    User->>UI: Select a result or tap a substitute action
    UI->>APP: Send selection reference in the active envelope
    APP->>REG: Dispatch get_recipe for the resolved selection
    REG->>F7: Read authoritative record via Feature 8
    F7-->>REG: Return record with source and nutrition status
    APP->>REG: Dispatch get_essential_optional and compare_ingredients
    REG->>F7: Read saved labels; compare bound user ingredients
    F7-->>REG: Return labels and required-only comparison
    alt Substitute tapped
        APP->>REG: Dispatch suggest_substitute for that ingredient
        REG->>F7: Curated lookup only
        F7-->>REG: Return suggestions or none available
    end
    APP->>REG: Optionally dispatch find_articles and find_videos
    REG->>WEB: Bounded related-content requests
    WEB-->>REG: Return validated links or bounded failure
    REG-->>APP: Return detail outcome; related failure omits its section
    APP-->>UI: Render detail page
    UI-->>User: Show recipe, comparison, and optional links
```

## 4. Preference change rerun

```mermaid
sequenceDiagram
    actor User
    participant UI as Feature 1 UI
    participant APP as Feature 1 orchestrator
    participant F3 as Feature 3 preference policy
    participant REG as Feature 10 tool registry

    User->>UI: Change a preference during the conversation
    UI->>APP: Send update with expected preference revision
    APP->>F3: Validate and merge only the changed setting
    F3-->>APP: Return normalized set or validation error
    APP->>APP: Persist atomically; advance request generation
    APP->>REG: Rerun the active chain sequence with the new revision
    REG-->>APP: Return result bound to the new revision
    APP->>APP: Accept only if revision and generation still match
    APP-->>UI: Show updated results or mark prior results stale
    UI-->>User: Show current results for saved preferences
```

The model is not consulted to decide the rerun; phrasing happens only after
tool results return.

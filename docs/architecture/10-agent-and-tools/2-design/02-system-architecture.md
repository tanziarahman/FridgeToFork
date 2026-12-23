# System Architecture

## Scope and boundaries

Feature 10 is a contract layer executed by Feature 1's orchestrator inside
the modular monolith. It creates no service or deployment unit.

- **Feature 1** owns turn execution: authentication, conversation context,
  request envelope (idempotency/correlation/generation), message
  persistence, and tool dispatch.
- **Feature 10** owns the tool registry/contracts, error taxonomy, chain
  sequences, and model-boundary rules.
- **Features 3–9** implement tool behaviour and data behind those contracts.
- **LLM provider** (external, fake by default) receives bounded,
  conversation-scoped context plus validated tool output, and returns either
  a structured intent proposal or explanatory text — both treated as
  untrusted until validated/rendered.

Feature 1 Gate 0 has approved Python 3.12, FastAPI/Uvicorn, PostgreSQL 16,
pytest, and the shared Docker runtime. The agent framework and LLM provider
remain open; diagrams are logical.

## Tool registry

| Tool | Owner | Purpose | Used when |
|---|---|---|---|
| `find_by_ingredients` | F4/F8 | Rank local recipes by available ingredients + cuisine/preferences | Ingredient chain |
| `find_by_dish` | F5/F8 | Fuzzy local dish candidates with explicit match status | Dish chain, first |
| `compare_ingredients` | F4/F7/F9 | User ingredients vs recipe needs (required only) | After a candidate/recipe is chosen |
| `get_essential_optional` | F9 (read via F8) | Saved ESSENTIAL/OPTIONAL labels for a recipe | Comparison/detail reads; never generates |
| `get_recipe` | F7/F8 | Authoritative recipe record for a resolved selection | Detail page |
| `suggest_substitute` | F7 (data F8) | Curated substitutes for one missing ingredient | Detail page, on tap |
| `find_recipe_web` | F5/F1 web tools | Validated web recipe extraction | Only genuine local dish miss |
| `find_articles` | F1 web tools / F7 | ≤2 related articles | Optional detail section |
| `find_videos` | F1 web tools / F7 | ≤2 related videos | Optional detail section |

## Boundary and container view

Every arrow is labeled. Modules are logical, not services.

```mermaid
flowchart LR
    U[User] -->|typed form or free-form request| UI[Feature 1 UI]
    UI -->|request envelope: auth, conversation, idempotency, generation| APP[Feature 1 orchestrator]
    APP -->|typed intent directly, or bounded conversation context| LLM[LLM provider or fake]
    LLM -->|structured intent proposal or clarification| APP
    APP -->|validate intent and arguments| REG[Feature 10 tool registry]
    REG -->|find_by_ingredients or find_by_dish call| SEARCH[Features 4/5 via Feature 8]
    SEARCH -->|ranked candidates with status evidence| REG
    REG -->|compare, labels, recipe, substitute calls| DETAIL[Features 7/9 via Feature 8]
    DETAIL -->|comparison, labels, record, suggestions| REG
    REG -->|web recipe, articles, videos calls| WEB[Feature 1 web tools]
    WEB -->|validated candidates or links| REG
    REG -->|typed tool result with error taxonomy| APP
    APP -->|validated tool output only, for phrasing| LLM
    LLM -->|explanation text without new facts or links| APP
    APP -->|persist messages and render result| UI
    UI -->|show tool-backed answer| U
```

## Chain sequences (deterministic)

- **Ingredient chain:** `find_by_ingredients` → (on selection)
  `get_essential_optional` + `compare_ingredients` → `get_recipe` →
  optional `suggest_substitute`, `find_articles`, `find_videos`.
- **Dish chain:** `find_by_dish` → only on no-plausible-local status,
  `find_recipe_web` → detail via `get_recipe` (+ comparison when ingredient
  context exists) → optional related tools.
- **Preference change:** Feature 3 saves the updated set; the orchestrator
  reruns the same sequence with the new revision. The model never re-decides
  filters.

## Failure behavior

A tool outcome is one of: success with data, legitimate no-match (with
reason), validation error, unauthorized, provider failure, unavailable, or
stale/superseded. Only success carries data into phrasing; every other
outcome renders its own bounded message and is never narrated as an empty
success.

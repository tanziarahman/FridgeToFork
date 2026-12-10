# System Architecture

## Scope and constraints

Feature 5 defines the dish-name search flow over existing Feature 1 and Feature
8 boundaries. Feature 1 authenticates the user, orchestrates the request and
web tools, and owns conversation context. Feature 8 performs local catalogue
queries, validates structured web extractions, and persists web-recipe content
only when source terms permit it. Feature 6 renders and selects candidates.

The application stack, web provider, provider quotas, and extraction technology
are not selected. Diagrams show logical boundaries, not new deployments.

## Logical components

- **Recipe Agent UI (Feature 1):** collects a recipe/dish name on the
  Recipe-name path and displays the structured outcome through Feature 6.
- **Feature 1 application orchestrator:** requires a valid signed-in session,
  resolves account-owned conversation context, sends the typed dish name to
  Feature 8 before any model call, and invokes the existing web tools only
  when Feature 8 reports no plausible local match.
- **Feature 8 catalogue/search module:** pins an active catalogue snapshot,
  returns fuzzy local candidates, similar catalogue dishes, and an explicit
  `PLAUSIBLE` / `WEAK_ONLY` / `NONE` status using the approved threshold.
- **Feature 1 web tools:** search and extract from an approved provider when
  there is no plausible local match. Retrieved content and URLs are untrusted.
- **Provider admission control (inside Feature 1 web tools):** coordinates
  provider-wide quota, concurrency, and cost limits across app instances and
  retries; no separate deployed limiter is introduced.
- **Feature 8 web-recipe data boundary:** validates the structured extraction,
  checks the permitted cache first, tags accepted recipes **From the web**, and
  persists content only when source permission and the stricter cache-quality
  gate both pass.
- **Shared application data store:** contains the local catalogue, conversation
  data, and only permitted web-recipe cache records.
- **Feature 6 result presentation:** receives source-tagged candidates,
  near-misses, and no-reliable-result outcomes.
- **Managed identity service:** external Feature 1 dependency for required
  sign-in; provider selection remains open.

## Context diagram

```mermaid
flowchart LR
    U[User] -->|enters a dish name and submits| UI[Recipe Agent UI]
    UI -->|sends typed dish-search request and signed-in session context| APP[Feature 1 application orchestrator]
    APP -->|validates identity and conversation ownership| ID[Feature 1 identity adapter]
    APP -->|requests local fuzzy candidates| CAT[Feature 8 catalogue/search module]
    CAT -->|reads pinned local snapshot| DB[(Shared application data store)]
    CAT -->|returns candidates, snapshot, and match status| APP
    APP -->|checks permitted fresh web-recipe cache after local miss| WR[Feature 8 web-recipe data boundary]
    WR -->|reads only permitted unexpired entries| DB
    WR -->|returns cache hit or cache miss| APP
    APP -->|requests provider-wide quota and cost admission after cache miss| BUDGET[Feature 1 provider admission control]
    BUDGET -->|reserves shared quota/cost budget| DB
    BUDGET -->|grants request or returns exhausted status| APP
    APP -->|searches and extracts only after admission| WEB[Feature 1 web tools/provider]
    WEB -->|returns untrusted extraction and source URL| APP
    APP -->|submits structured extraction for validation| WR
    WR -->|stores content only after permission and cache-quality checks| DB
    WR -->|returns validated recipe or rejection| APP
    APP -->|sends source-tagged outcome and local suggestions| R[Feature 6 result presentation]
    R -->|renders candidates and source attribution| UI
```

Arrows are logical calls/data flow. Feature 1, Feature 8, and Feature 6 remain
modules in the existing application; Feature 5 adds no service boundary.

## Trust and data boundaries

- The application derives account and conversation ownership from the verified
  session; never trust a client-supplied owner ID.
- Local search and ranking remain application-controlled and deterministic.
- Typed dish-name requests bypass LLM interpretation before local search. If
  response wording uses the LLM, call it only after candidate selection and
  within Feature 1's per-turn limits.
- Treat web pages, extracted recipe text, and provider-returned URLs as untrusted
  input. Validate them before display or persistence.
- Enforce bounded field lengths, ingredient counts, and aggregate extraction
  size at the Feature 1/8 boundaries before storing or rendering.
- Use only tool-returned source URLs; do not let an LLM create or rewrite links.
- Persist web content only after both source-permission evidence and the
  stricter Feature 8 cache-quality gate pass.
- The response-generation model may phrase validated data but cannot create
  candidates or change their source/quality status.

## Feature boundary

Feature 5 documents the local-first/fallback behavior and typed outcome
contract. Feature 8 returns explicit local-match status; Feature 1 owns the
decision to invoke web search/extraction. Feature 8 owns catalogue and
data-quality operations, and Feature 6 owns result presentation. No local
plausible-match threshold is invented here; it is an open Feature 8 evaluation
decision.

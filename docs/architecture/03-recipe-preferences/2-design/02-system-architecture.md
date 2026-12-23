# System Architecture

## Scope and boundaries

Feature 3 defines preference values, validation, updates, and interaction
semantics inside the existing modular monolith. It does not create an
independent preference service.

- **Feature 1** owns authenticated access, conversation-scoped persistence,
  preference UI, and orchestration.
- **Feature 3** owns the preference contract and behavior: strict versus soft
  semantics, field validation/merge, and policy for user-approved relaxation.
- **Feature 8** applies preferences to authoritative recipe, nutrition, and
  quality data. It returns explicit candidate-level preference evidence.
- **Feature 4 / Feature 5** continue to own ingredient/dish search intent and
  search-specific matching, and preserve Feature 8's evidence without
  reinterpreting it.
- **Feature 6** renders the statuses returned by the owning search/data layer;
  it does not infer a preference match.
- **Feature 7** is not changed by this feature.

The application language, framework, database engine, test runner, and final
container ports remain unselected.

## Logical components

- **Preference UI/orchestration (Feature 1):** presents strict filters
  separately from the optional ranking goal, derives available user choices
  from active preferences and Feature 8 evidence, and owns the interaction.
- **Conversation preference record (Feature 1 storage):** stores the current
  normalized preference set under the owning conversation. It is not
  account-wide.
- **Preference policy module (Feature 3):** validates values, applies partial
  updates, preserves unchanged values, and defines which user-selected changes
  are valid. It does not own UI prompts or candidate evaluation.
- **Recipe query and quality modules (Feature 8):** apply strict diet/calorie
  constraints and return candidate-level data-quality and preference evidence,
  including whether a soft-goal value is eligible for comparison.
- **Search modules (Features 4/5):** own path-specific relevance and ranking.
  They keep their primary relevance/ingredient-fit order ahead of any
  soft-goal ordering, and pass Feature 8's evidence through unchanged.
- **Result view (Feature 6):** displays reliable matches and separately
  classified unverified/near-miss candidates.

## Boundary and container view

Every arrow is labeled with the action or data crossing the boundary. All
application modules below are logical components, not separate services.

```mermaid
flowchart LR
    U[User] -->|sets or changes preference| UI[Feature 1 UI]
    UI -->|conversation ID plus preference update| APP[Feature 1 orchestrator]
    APP -->|verified session and conversation ownership check| IDP[Managed identity]
    APP -->|load or save conversation preference| DB[(Shared application database)]
    APP -->|validate and merge typed values| F3[Feature 3 preference policy]
    F3 -->|normalized preference set or validation outcome| APP
    APP -->|search intent plus normalized preferences| SEARCH[Feature 4 or 5 search]
    SEARCH -->|catalogue query and preference criteria| F8[Feature 8 catalogue and quality modules]
    F8 -->|snapshot-bound recipe and quality reads| DB
    DB -->|recipe data and quality statuses| F8
    F8 -->|ordered candidates, match evidence, and unmet constraints| SEARCH
    SEARCH -->|ranked candidate outcome| APP
    APP -->|typed result state and preference status| VIEW[Feature 6 result view]
    VIEW -->|render results and status| UI
    UI -->|show results or ask before relaxation| U
```

The identity provider is an external dependency, not a Docker container owned
by Feature 3. Feature 3 adds no direct database, identity-provider, LLM, or web
provider calls.

## Preference application order

1. Feature 1 authorizes the active conversation.
2. Feature 3 validates and normalizes the current preference update.
3. Feature 1 persists the updated preference set to that conversation.
4. Feature 1 advances its search generation for each dispatched intent and
   sends the normalized set with the typed search request.
5. Feature 8 applies preferences using its authoritative data and quality
   policy; Features 4/5 preserve the returned evidence.
6. Search relevance and ingredient fit remain primary ordering criteria.
7. Features 4/5 may use Feature 8's eligible soft-goal evidence only after
   primary path relevance/ingredient-fit criteria; they do not recalculate or
   rewrite the evidence.
8. Feature 6 presents upstream evidence without inference.

Feature 8 owns the candidate-evidence schema. Feature 3 requires the shared
contract to distinguish calculation/provenance from quality-gate eligibility,
but does not prescribe Feature 8's status fields. Freeze that shared contract
under F3-D18. The meaning of an estimated value for a strict calorie match is
open under F3-D23.

Under the currently confirmed rule, values classified as estimated do not
satisfy a strict calorie limit or earn a soft-goal ranking advantage. Feature 8
describes its calculated recipe nutrition as estimates, so the exact strict
match predicate must be resolved with the owner before implementation. Do not
relabel estimates as measured values to bypass that decision.

## Web fallback and result-status integration

Feature 3's confirmed behavior is that a preference-only no-match must not
trigger web fallback. Preserve Feature 5's existing fallback trigger: no
plausible local dish candidate. A local candidate that exists but fails a
strict preference does not by itself trigger web search.

When dish-name fallback is triggered because no plausible local candidate
exists, Feature 8 validates web candidates and returns the same per-filter
evidence. A web candidate whose calorie or diet status is unknown is not a
strict match; where display is permitted, Feature 6 may show it separately as
unverified. Features 4/5 preserve that evidence through Feature 1 to Feature 6.

The current Feature 8 draft permits web fallback when no candidate qualifies
for hard constraints. That draft conflicts with this confirmed policy and must
be reconciled before implementation. This Feature 3 design does not silently
rewrite Feature 8's documents.

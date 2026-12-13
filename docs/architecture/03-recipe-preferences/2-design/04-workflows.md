# Boundary Workflows

## 1. Save preferences and search

```mermaid
sequenceDiagram
    actor User
    participant UI as Feature 1 UI
    participant App as Feature 1 orchestrator
    participant Auth as Managed identity
    participant DB as Shared application database
    participant F3 as Feature 3 preference policy
    participant Search as Feature 4 or 5 search
    participant F8 as Feature 8 catalogue and quality modules
    participant F6 as Feature 6 result view

    User->>UI: Submit preference choices with a search
    UI->>App: Send conversation reference, search intent, and preference update
    App->>Auth: Verify authenticated session
    Auth-->>App: Return verified identity or authorization failure
    App->>App: Verify conversation belongs to the identity
    App->>DB: Load current preferences for the owned conversation
    DB-->>App: Return current preference set or storage failure
    App->>F3: Validate update and merge provided fields
    F3-->>App: Return normalized set or field validation errors
    App->>DB: Atomically compare expected revision, save set, increment revision
    DB-->>App: Confirm save or return conflict/ambiguous outcome
    App->>App: Advance Feature 1 search generation for this intent
    App->>Search: Dispatch intent with normalized preferences, revision, generation
    Search->>F8: Request candidates with preference criteria
    F8->>DB: Read pinned recipe, diet, nutrition, and quality data
    DB-->>F8: Return candidate data and provenance
    F8->>F8: Enforce strict filters and apply eligible soft-goal ordering
    F8-->>Search: Return ordered candidates and explicit status evidence
    Search-->>App: Return candidates, source outcome, revision, generation, and continuation
    App->>App: Accept only if revision and generation remain active
    App->>F6: Pass typed result state and preference evidence
    F6-->>UI: Render reliable results and separate unverified possibilities
    UI-->>User: Show results without inventing match claims
```

## 2. Change a preference during a conversation

```mermaid
sequenceDiagram
    actor User
    participant UI as Feature 1 UI
    participant App as Feature 1 orchestrator
    participant F3 as Feature 3 preference policy
    participant DB as Shared application database
    participant Search as Feature 4 or 5 search

    User->>UI: Change one preference field
    UI->>App: Send conversation reference, changed field, and current revision
    App->>App: Reauthorize conversation ownership and reject stale revisions
    App->>DB: Load current conversation preferences
    DB-->>App: Return current values
    App->>F3: Replace changed field and retain omitted fields
    F3-->>App: Return normalized preference set and next revision
    App->>DB: Atomically compare revision, persist merged values, increment revision
    DB-->>App: Confirm update or return conflict/ambiguous outcome
    App->>App: Advance Feature 1 search generation for this dispatch
    App->>Search: Rerun active search with the updated set
    Search-->>App: Return outcome with used preference revision and generation
    App->>App: Accept only if both revision and active generation still match
    App-->>UI: Show current results or mark prior results stale and offer retry
    UI-->>User: Show updated results and current preference choices
```

If the database acknowledgement is lost, Feature 1 reconciles the update using
its operation/idempotency mechanism before retrying; it must not apply the
partial update twice. Feature 1 advances the search generation for every
dispatched search intent, even when the preference revision is unchanged. If
the preference save succeeds but search fails, the new preference remains
current, while prior results are visibly stale and cannot be presented as
matching the new revision. Retry searches with the saved preferences without
replaying the preference mutation.

## 3. Ask before relaxing a strict filter

```mermaid
sequenceDiagram
    actor User
    participant UI as Feature 1 UI
    participant App as Feature 1 orchestrator
    participant F3 as Feature 3 preference policy
    participant F8 as Feature 8 catalogue and quality modules
    participant DB as Shared application database
    participant Search as Feature 4 or 5 search

    Search-->>App: Return no strict matches and candidate/quality evidence
    App->>App: Derive choices from active preferences and returned evidence
    App-->>UI: Show no-match state and available changes
    UI-->>User: Ask which strict filter, if any, to relax
    User->>UI: Select a filter change or keep current settings
    UI->>App: Send explicit selected change and conversation revision
    App->>App: Reauthorize conversation and validate active revision
    alt User keeps current settings
        App-->>UI: Preserve current preferences and no-match result; do not rerun
    else User selects a higher calorie limit
        App->>F8: Request evidence for a relevant candidate meeting other strict filters
        F8->>DB: Read verified per-serving values and quality status
        DB-->>F8: Return eligible values, provenance, and snapshot or none
        F8-->>App: Return proposed value and bound candidate/snapshot evidence or none
        App->>App: Bind proposal to conversation, preference revision, search generation, snapshot
        App-->>UI: Present proposed value and its effect
        UI-->>User: Ask user to confirm the proposed value
        User->>UI: Confirm or decline proposed value
        UI->>App: Send confirmation/cancellation with proposal reference
        alt User confirms
            App->>App: Revalidate conversation, revision, generation, and snapshot
            App->>F3: Validate and merge confirmed calorie limit only
            F3-->>App: Return updated preference set and revision
            App->>DB: Atomically compare revision, persist change, increment revision
            DB-->>App: Confirm save or return conflict/ambiguous outcome
            App->>App: Advance Feature 1 search generation
            App->>Search: Rerun only after successful save
            Search-->>App: Return outcome with used revision/generation
            App->>App: Accept only if revision/generation still match
            App-->>UI: Show results or the new no-match state
        else User declines
            App-->>UI: Preserve current preferences and no-match result; do not rerun
        end
    else User selects another strict filter change
        App->>F3: Validate and merge only that selected change
        F3-->>App: Return updated preference set and revision
        App->>DB: Atomically compare revision, persist change, increment revision
        DB-->>App: Confirm save or return conflict/ambiguous outcome
        App->>App: Advance Feature 1 search generation
        App->>Search: Rerun only after successful save
        Search-->>App: Return outcome with used revision/generation
        App->>App: Accept only if revision/generation still match
        App-->>UI: Show results or the new no-match state
    end
```

If the user declines, no preference changes and no rerun is dispatched. If a
confirmed relaxation still produces no results, the application may offer the
remaining available user-controlled changes; it must not make them itself.
Feature 1 owns the interaction and determines available choices from the active
preference set and Feature 8 evidence; Feature 3 supplies validation/merge
policy only.

## 4. Stored data and failures

- Feature 1 stores only the current preference state and revision with the
  conversation. No additional user profile or search-history record is added.
- Authorization, preference validation, or persistence failure prevents search
  dispatch.
- A Feature 8 quality/data failure is not treated as an empty successful result.
- Stale updates and late search results must not overwrite a newer preference
  revision or active search.
- No web search is triggered solely because strict preferences produce no
  local match. Existing dish-name fallback behavior must be reconciled across
  Features 1, 5, and 8 before implementation.

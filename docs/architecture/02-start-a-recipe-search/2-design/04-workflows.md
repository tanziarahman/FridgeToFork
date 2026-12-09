# Boundary Workflows

## 1. Select and confirm a path

The path-selection screen is local UI state and does not write to the server.

```mermaid
sequenceDiagram
    actor User
    participant UI as Recipe Agent UI
    User->>UI: Select Recipe name or Ingredients
    UI-->>User: Show selected path and Confirm action
    User->>UI: Confirm selected path
    UI-->>User: Show the matching path-specific form
    User->>UI: Go back before search if the path is wrong
    UI-->>User: Clear path-specific text when switching paths
```

## 2. Submit a structured request

```mermaid
sequenceDiagram
    actor User
    participant UI as Recipe Agent UI
    participant App as Feature 1 application orchestrator
    participant Auth as Feature 1 identity adapter
    participant Search as Feature 8 search module
    participant Conv as Feature 1 conversation module
    participant DB as Shared application data store

    UI->>App: Request supported cuisines and active snapshot version
    App->>Search: Load supported cuisine options
    Search->>DB: Read cuisine values/counts from active snapshot
    DB-->>Search: Return cuisine options and snapshot version
    Search-->>App: Return cuisine options and snapshot version
    App-->>UI: Return cuisine options and snapshot version
    User->>UI: Enter recipe name, or ingredients and optional cuisine
    User->>UI: Press Search when input is non-empty
    UI-->>User: Immediately show progress and disable Search
    UI->>App: Submit typed path request and idempotency key over signed-in session
    App->>Auth: Validate required signed-in session
    Auth-->>App: Return verified identity or authentication error
    App->>Conv: Resolve/create active conversation for verified account
    Conv-->>App: Return owned conversation context or safe error
    App->>App: Validate path-specific fields
    App->>App: Deduplicate key, scoped to verified account/conversation
    App->>Conv: Persist user turn before dispatch, if owner approves persistence
    Conv->>DB: Store user turn, path metadata, and idempotency key
    DB-->>Conv: Confirm persistence or return storage error
    App->>Search: Dispatch validated typed request
    Search->>DB: Pin active snapshot and read approved search data
    DB-->>Search: Return catalogue data, snapshot version, or storage error
    Search->>Search: Validate selected cuisine against the pinned snapshot
    Search-->>App: Return outcome or bounded search error
    App-->>UI: Return terminal outcome or bounded failure
    UI-->>User: Clear progress on response; continue or retain input for retry
```

The sequence describes logical calls; Feature 8 and Feature 1 modules are
in-process components, not separate services. The Feature 1 orchestrator owns
authorization and any conversation write; Feature 2 adds no competing
orchestration boundary.
Accounts are required by Feature 1's approved policy. Persist-before-dispatch is
the recommended design, pending the owner's answer in F2-D02. If approved, a
failed dispatch leaves the user turn recorded as an unsuccessful attempt; retry
must reuse its idempotency key and not append a duplicate turn. If persistence
is declined, the idempotency storage and operation-order design must be revisited
before implementation. No success is acknowledged when required persistence or
handoff failed.

## Failure cases

| Boundary/step | What can fail | Required behavior |
|---|---|---|
| UI validation | Empty recipe name/list or wrong path fields | Keep Search disabled; show an accessible validation message |
| UI to application | Network/timeout | Stop busy state, retain input, allow retry |
| Application authorization | Missing/expired session or conversation not owned by the signed-in user | Return an authentication/authorization error; do not fall back to guest or unscoped search |
| Application validation | Invalid path or field mismatch | Reject with a safe field-level error; do not dispatch |
| Catalogue validation | Unsupported cuisine or stale cuisine snapshot | Reject stale/invalid choice, refresh options, and retain ingredients |
| Conversation resolution | Missing/foreign conversation context | Resolve/create only within the verified account; otherwise reject without guest or unscoped fallback |
| Search handoff | Search module unavailable or rejects the request | Return a failure, not a successful empty result; retain user input |
| Persistence | Conversation/database write fails when persistence is required | Do not claim the turn was saved or the submission completed |
| Repeat submission | User clicks repeatedly or retries after timeout | Prevent concurrent UI submissions; deduplicate server-side using the required stable idempotency key |

Recipe matching, no-match handling, and result presentation are outside this
feature's workflow.

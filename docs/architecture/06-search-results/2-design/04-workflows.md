# Boundary Workflows

## 1. Render the initial result page

```mermaid
sequenceDiagram
    actor User
    participant UI as Recipe Agent UI
    participant APP as Feature 1 application orchestrator
    participant SEARCH as Feature 4 or Feature 5 search module
    participant VIEW as Feature 6 result view

    User->>UI: Submit an ingredient or dish-name search through its path
    UI->>APP: Send authorized search intent
    APP->>SEARCH: Request ranked candidates and match/source metadata
    SEARCH-->>APP: Return candidates, source outcomes, one continuation, and pending status references
    APP->>APP: Bind result set to verified account/conversation/search operation
    APP->>VIEW: Pass ordered page and partial/pending source status
    VIEW->>VIEW: Preserve order and derive source/quality sections
    VIEW-->>UI: Render reliable cards plus a separate Other possibilities section
    UI-->>User: Show up to the approved initial limit of reliable results
```

## 2. Reconcile a pending source

```mermaid
sequenceDiagram
    actor User
    participant UI as Recipe Agent UI
    participant APP as Feature 1 application orchestrator
    participant SEARCH as Feature 4 or Feature 5 search module
    participant VIEW as Feature 6 result view

    UI-->>User: Show source-specific pending state and Check status action
    User->>UI: Ask to check pending search status
    UI->>APP: Send opaque operation_status_ref
    APP->>APP: Reauthorize account/conversation and validate search generation
    APP->>SEARCH: Reconcile existing operation; do not start a new search
    SEARCH-->>APP: Return pending, completed candidates, or bounded failure
    APP-->>VIEW: Send updated source outcome and any completed candidates
    VIEW->>VIEW: Merge candidates into the same result set without duplicates
    VIEW-->>UI: Update pending/status state and preserve existing results
```

## 3. Load more candidates

```mermaid
sequenceDiagram
    actor User
    participant UI as Recipe Agent UI
    participant APP as Feature 1 application orchestrator
    participant SEARCH as Feature 4 or Feature 5 search module
    participant VIEW as Feature 6 result view

    User->>UI: Select See more for the result set
    UI->>VIEW: Set result list to loading
    VIEW->>APP: Request next page with opaque query-level continuation handle
    APP->>APP: Reauthorize context and bind request to active search generation
    APP->>SEARCH: Coalesce duplicate cursor requests and fetch one ranked page
    SEARCH-->>APP: Return ordered candidates, next cursor, end, or bounded error
    APP-->>VIEW: Return typed page outcome for the active search generation
    alt Page success
        VIEW->>VIEW: Deduplicate and append; derive source/quality sections
        VIEW-->>UI: Show appended cards and next/end state for the result set
    else Page failure
        VIEW->>VIEW: Preserve loaded cards and clear loading state
        VIEW-->>UI: Show retryable page-level error
    else Repeated/stalled cursor or superseded search response
        VIEW->>VIEW: Reject response and preserve current result set
        VIEW-->>UI: Show bounded stalled-page status or ignore stale response
    end
```

## 4. Select a candidate and open details

```mermaid
sequenceDiagram
    actor User
    participant UI as Recipe Agent UI
    participant APP as Feature 1 application orchestrator
    participant VIEW as Feature 6 result view
    participant DETAIL as Feature 7 detail flow
    participant DB as Shared application data store

    User->>UI: Select a result card
    UI->>VIEW: Send opaque selection handle
    VIEW->>APP: Request authorized detail handoff
    APP->>APP: Reauthorize conversation and resolve server-owned candidate/source/snapshot
    APP->>DETAIL: Resolve authoritative recipe details
    DETAIL->>DB: Read pinned local/permitted-cache record or resolve transient handle
    DB-->>DETAIL: Return details or stale/expired/unavailable status
    DETAIL-->>APP: Return detail outcome
    APP-->>UI: Open details or return a bounded error
    UI-->>User: Show the selected recipe or return to preserved results
```

Every arrow is labeled with the action/data. Features 1, 4, 5, 6, and 7 are
logical modules in the shared application, not separate services.

## Stored data and failures

- Feature 6 stores no durable result copies; result and pagination state is
  transient UI state.
- Uncertain, near-miss, and similar-dish candidates are returned/displayed in
  **Other possibilities**, outside the reliable top-three list.
- Feature 4/5 owns candidate data and the single continuation reference;
  Feature 7 owns detail retrieval. Source-specific statuses are preserved so
  one source can succeed while another is pending/unavailable.
- If an upstream call fails, do not erase already rendered results or present an
  empty success-shaped list.
- If a selected candidate is stale/unavailable or a transient web handle has
  expired, retain the result page and offer a safe return/retry path.

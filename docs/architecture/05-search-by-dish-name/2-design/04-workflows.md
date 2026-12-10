# Boundary Workflows

## 1. Local-first dish search

```mermaid
sequenceDiagram
    actor User
    participant UI as Recipe Agent UI
    participant APP as Feature 1 application orchestrator
    participant AUTH as Feature 1 identity adapter
    participant CAT as Feature 8 catalogue/search module
    participant DB as Shared application data store
    participant R as Feature 6 result presentation

    User->>UI: Enter dish name and press Search
    UI->>APP: Submit typed request with signed-in session context
    APP->>AUTH: Verify session and account
    AUTH-->>APP: Return verified identity or authentication error
    APP->>CAT: Search local catalogue with dish name and approved filters
    CAT->>DB: Pin active snapshot and read local candidates
    DB-->>CAT: Return candidates and quality/source data
    CAT->>CAT: Evaluate candidate plausibility using approved threshold
    CAT-->>APP: Return plausible candidates or no-plausible-match outcome
    APP->>R: Send source-tagged local candidates
    R-->>UI: Render local results for user selection
```

## 2. Web fallback after no plausible local result

```mermaid
sequenceDiagram
    participant APP as Feature 1 application orchestrator
    participant BUDGET as Feature 1 provider admission control
    participant WEB as Feature 1 web search/extraction tools
    participant WR as Feature 8 web-recipe data boundary
    participant DB as Shared application data store
    participant CAT as Feature 8 catalogue/search module
    participant R as Feature 6 result presentation
    participant UI as Recipe Agent UI

    APP->>WR: Look up a fresh permitted cache entry for the normalized dish
    WR->>DB: Read permitted non-expired cache by agreed cache key
    DB-->>WR: Return validated cache hit or cache miss
    alt Cache hit
        WR-->>APP: Return cached web candidate and source attribution
        APP->>R: Send source-tagged cached candidate
        R-->>UI: Render cached candidate as From the web
    else Cache miss
        APP->>BUDGET: Reserve provider-wide quota/cost and single-flight key
        BUDGET->>DB: Atomically reserve shared budget and duplicate guard
        DB-->>BUDGET: Grant reservation or report exhausted/in-progress
        alt Budget exhausted
            BUDGET-->>APP: Return provider-budget-exhausted status
            APP->>APP: Set no-usable-web-result outcome
        else Identical operation already running
            BUDGET-->>APP: Return existing operation status
            APP->>R: Send existing pending outcome
            R-->>UI: Show pending status without starting duplicate web work
        else Budget reserved
            APP->>APP: Check remaining end-to-end deadline and retry state
            APP->>WEB: Search/extract dish under remaining request deadline
            WEB-->>APP: Return extraction, explicit no-results, provider error, or ambiguous completion
            alt Extraction returned
                APP->>WR: Submit structured extraction and source metadata
                WR->>WR: Bound fields; validate schema, quality, and source terms
                alt Display quality passes and cache quality plus permission pass
                    WR->>DB: Idempotently persist with agreed cache-write key
                    DB-->>WR: Confirm write or report outcome unknown
                    opt Cache write outcome unknown
                        WR->>DB: Reconcile by the same cache-write key
                        DB-->>WR: Return committed entry, confirmed absence, or unresolved status
                    end
                    WR-->>APP: Return cached, transient-only, or cache-status-unknown candidate
                else Valid for display but cache is not permitted/eligible
                    WR->>WR: Confirm source terms permit transient display
                    WR-->>APP: Return transient-only candidate only if display is permitted
                else Source terms do not permit display
                    WR-->>APP: Reject content with permission-denied status
                    APP->>APP: Set no-usable-web-result outcome
                else Missing, oversized, unsafe, or low-quality fields
                    WR-->>APP: Reject extraction with bounded validation reason
                    APP->>APP: Set no-usable-web-result outcome
                end
            else No web results or provider failure
                APP->>APP: Set no-usable-web-result outcome with distinct reason
            else Provider completion is ambiguous
                APP->>APP: Keep operation pending/unknown; do not redispatch blindly
            end
        end
        opt No usable web result
            APP->>CAT: Request similar local dishes and retain eligible near-misses
            CAT->>DB: Read catalogue-backed similar candidates
            DB-->>CAT: Return actual local candidates
            CAT-->>APP: Return suggestions or no-reliable-result
            APP->>R: Send one consistent no-usable-web-result outcome
            R-->>UI: Render near-misses/suggestions or a clear no-result state
        end
    end
```

Every arrow is labeled with the operation or returned data. Feature 1/8/6
participants are logical modules within the existing application, not separate
containers.

## Failure behavior

| Step | Failure | Required behavior |
|---|---|---|
| Input/authentication | Empty name, expired session, foreign conversation | Reject safely; do not dispatch or expose another account's data |
| Local catalogue | Database/catalogue unavailable | Report search unavailable; do not mislabel it as no match |
| Local matching | Only weak candidates | Use the approved threshold; preserve them only as disclosed near-misses if Feature 8 permits |
| Cache lookup | Store unavailable | Do not call provider without cache/budget checks; return a bounded unavailable or pending outcome |
| Provider budget | Global quota/cost exhausted or duplicate request running | Do not call provider; run common local near-miss/similar-dish recovery |
| Web provider | Timeout, quota, unavailable provider | Keep provider failure distinct, then use common local recovery |
| Web result | Provider returns no results | Keep no-web-results distinct from provider failure, then use common local recovery |
| Extraction | Missing source URL, ingredients, quantities, instructions, malformed fields | Reject as a usable web recipe |
| Extraction limits/quality | Oversized, unsafe, or low-quality fields | Reject or keep transient according to the owner-approved display/cache thresholds; never cache uncertain quality |
| Source policy | Permission to retain content is absent or uncertain | Do not cache; return transiently only if display-quality checks pass |
| Persistence | Cache-write timeout or uncertain commit | Reconcile by the same idempotency key before retrying or claiming cache status |
| End-to-end deadline | Total local/web/extraction budget expires | Stop further calls and return a typed timeout/pending outcome, not “no match” |
| Identity/conversation failure | Invalid or foreign context | Fail closed; do not reveal account or conversation data |

## Stored data

- Feature 5 itself stores no data.
- The shared catalogue is read from the active snapshot.
- A fresh permitted cache lookup happens before provider calls; its key and
  freshness policy are open decisions.
- Feature 8 may store a validated web recipe only after permitted reuse is
  established; otherwise the result is transient.
- Conversation messages follow Feature 1's persistence/retention decision.

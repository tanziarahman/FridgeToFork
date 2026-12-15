# Boundary Workflows

## 1. Offline classification run

```mermaid
sequenceDiagram
    actor Operator
    participant PREP as data-prep job
    participant DB as Shared application database
    participant CLF as Classifier provider or fake
    participant GATE as Feature 9 validation policy
    participant RPT as Host-visible report directory

    Operator->>PREP: Start classification for a snapshot version (dry-run first)
    PREP->>DB: Load staging recipes and canonical ingredient lines
    DB-->>PREP: Return unclassified recipes with ingredient lines
    PREP->>PREP: Deduplicate by cache key; skip already approved
    PREP-->>Operator: Show dry-run counts before any provider call
    loop Bounded batches
        PREP->>CLF: Send dish name and ingredient lines for one recipe
        CLF-->>PREP: Return structured labels with confidence
        PREP->>GATE: Validate output shape and apply confidence gate
        alt Valid and confidence passes
            GATE-->>PREP: Approved labels
            PREP->>DB: Write snapshot-bound IngredientRole rows
        else Invalid or low confidence
            GATE-->>PREP: Pending or rejected outcome
            PREP->>DB: Record non-approved outcome without confirmed labels
        end
    end
    PREP->>RPT: Write coverage and pending-review report
    RPT-->>Operator: Show approved, pending, rejected counts
```

## 2. Operator review of uncertain labels

```mermaid
sequenceDiagram
    actor Operator
    participant RPT as Quality and review report
    participant PREP as data-prep job
    participant DB as Shared application database

    Operator->>RPT: Inspect pending or rejected recipes and ingredients
    RPT-->>Operator: Show dish, ingredient lines, draft labels, confidence
    Operator->>PREP: Record approve or reject decisions for listed items
    PREP->>DB: Apply decisions as manual_review labels with review state
    DB-->>PREP: Confirm updated rows
    PREP->>RPT: Refresh coverage counts
    RPT-->>Operator: Show remaining pending items
```

## 3. Read labels at search or detail time (no classification)

```mermaid
sequenceDiagram
    actor User
    participant APP as Feature 1 orchestrator
    participant F4 as Feature 4 search or Feature 7 detail
    participant F8 as Feature 8 read boundary
    participant DB as Shared application database

    User->>APP: Search by ingredients or open a recipe
    APP->>F4: Request matches or detail for the active snapshot
    F4->>F8: Read saved essential and optional labels
    F8->>DB: Read IngredientRole rows for the pinned snapshot
    DB-->>F8: Return approved labels or uncertain status
    alt Recipe fully approved
        F8-->>F4: Return essential set for confirmed matching
    else Missing, pending, or rejected labels
        F8-->>F4: Return uncertain status for the recipe
        F4-->>APP: Show separately as uncertain, never confirmed
    end
    APP-->>User: Show results using saved labels only
```

## 4. Stored data and failures

- Labels, runs, and cache keys live in the shared database under Feature 8's
  snapshot boundary; reports are host-visible files under
  `recipe-data/reports/<snapshot-version>/`.
- Provider outage, malformed output, or an interrupted run leaves affected
  recipes unclassified/pending and resumable — never partially approved.
- Promotion of a snapshot with partial coverage is allowed; the report must
  state coverage, and uncertain recipes cannot be confirmed matches.

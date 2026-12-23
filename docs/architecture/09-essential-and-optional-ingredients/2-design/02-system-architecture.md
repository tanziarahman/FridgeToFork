# System Architecture

## Scope and boundaries

Feature 9 is a data-preparation policy and contract, executed by Feature 8's
one-shot `data-prep` job inside the shared application. It adds no service,
worker, queue, or cache container.

- **Feature 9** owns the classification contract: inputs, structured output,
  validation, confidence/review thresholds, cache key, and saved-label shape.
- **Feature 8** owns execution and storage: staging snapshots, canonical
  ingredient lines, the batch run, and the versioned label rows.
- **Classifier provider** (external, optional for the demo) drafts labels for
  one recipe at a time; tests use a fake. Only dish name + ingredient lines
  are sent.
- **Features 4/7** read saved labels through Feature 8's read boundary. The
  `get_essential_optional` tool returns saved labels only — it never calls a
  model.

Feature 1 Gate 0 has approved Python 3.12, FastAPI/Uvicorn, PostgreSQL 16,
pytest, and the shared Docker runtime. The optional classifier provider remains
open; diagrams are logical.

## Logical components

- **Batch runner (Feature 8 `data-prep`):** selects unclassified staging
  recipes, deduplicates by cache key, calls the classifier in bounded
  batches, and writes labels plus a coverage report.
- **Classifier adapter (Feature 9 contract):** sends one recipe's dish name
  and canonical ingredient lines; receives a structured label per ingredient
  with confidence. Fake implementation for tests/demo without a key.
- **Validator/gate (Feature 9 policy):** rejects structurally invalid output
  and routes by confidence: approved, pending review, or rejected.
- **Review step (operator, no UI):** the quality report lists pending items;
  the operator records approve/reject decisions that a later data-prep run
  applies.
- **Label store (shared database):** snapshot-bound `IngredientRole` rows
  plus a classification cache keyed by recipe signature.

## Boundary and container view

Every arrow is labeled. Application modules are logical, not services.

```mermaid
flowchart LR
    OP[Operator] -->|starts or resumes classification run| PREP[data-prep job in shared app image]
    PREP -->|reads staging recipes and canonical ingredients| DB[(Shared application database)]
    DB -->|unclassified recipe ingredient lines| PREP
    PREP -->|dish name plus ingredient lines only| CLF[Classifier provider or fake]
    CLF -->|structured labels with confidence| PREP
    PREP -->|validate and apply confidence gate| GATE[Feature 9 validation policy]
    GATE -->|approved labels| DB
    GATE -->|pending or rejected items| RPT[Quality and review report]
    OP -->|approve or reject pending items| PREP
    PREP -->|record review decisions| DB
    APP[Feature 4 or 7 via Feature 8 read boundary] -->|read saved labels for snapshot| DB
    DB -->|approved labels or uncertain status| APP
```

## Timing rule

Classification happens only inside data-prep runs against a staging or
promoted snapshot. Search and detail requests only read saved labels. A
recipe with missing, pending, or rejected labels is *uncertain* for
confirmed matching (Feature 4/F6-D06) — never a reason to call the classifier
mid-search.

## Failure behavior

- Provider unavailable or malformed output (after one bounded retry): those
  recipes stay unclassified and appear in the report; the run continues with
  the next batch.
- Interrupted runs resume by skipping already-approved labels for the
  snapshot; re-running is idempotent.
- A snapshot may be promoted with partial coverage; the report states the
  classified/approved/pending counts plainly.

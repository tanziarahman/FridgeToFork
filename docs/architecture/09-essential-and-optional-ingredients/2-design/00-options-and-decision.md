# Options and Decision

## Context

Feature 4 needs saved essential/optional labels before any search, and
Feature 8's snapshot model already stores an ingredient-role record with
confidence and review state. Still open there: how labels are generated, what
confidence is enough, and how uncertain labels are reviewed. The older
overview classified at first need during a search; Feature 4's later
owner-confirmed decision (F4-D05) forbids request-time classification.

## Options

### A. Offline LLM batch with validation, confidence gate, and review queue — selected

During data prep, an LLM helper labels each recipe's canonical ingredients in
batches. Structurally invalid or low-confidence output goes to a review queue
instead of the catalogue's confirmed labels. Results are cached by a
recipe-signature key and reused across snapshots.

- **Benefits:** Matches the overview's LLM-helper idea and Feature 4's
  timing rule; one-time cost, saved forever per snapshot; uncertainty stays
  visible instead of polluting confirmed matches.
- **Costs:** Needs output validation, a confidence threshold, and a simple
  operator review step.
- **Deployment:** One-shot `data-prep` command in the shared app image; the
  provider key lives only in that environment.

### B. Fully manual/rule-based classification of every recipe

- **Benefits:** No provider dependency or per-call cost.
- **Costs:** Thousands of recipes cannot be hand-labelled for a demo;
  keyword rules alone mislabel garnishes and core spices alike.
- **Deployment:** No provider, but effectively blocks the ingredient path.

### C. Classify at request time and cache (the older overview flow)

- **Benefits:** No batch job; labels appear lazily.
- **Costs:** Directly contradicts F4-D05; first searches pay latency and
  provider cost, and ranking quality depends on whichever model answered
  that day.
- **Deployment:** Adds a provider call to the search path. Rejected.

## Decision

**Option A is selected** (planner decisions F9-D01–F9-D04). Feature 9 owns the
classification policy and quality gates; Feature 8 owns running the batch and
storing labels in the snapshot. Rules may pre-label obvious garnishes later,
but they are not needed for the demo and must pass the same review gate.

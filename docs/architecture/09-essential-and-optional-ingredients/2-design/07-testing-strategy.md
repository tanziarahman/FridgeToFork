# Testing Strategy

Tests follow the project error-first rule and run inside Docker after the
shared runtime is selected. No test framework, provider key, or live call is
assumed; the classifier is faked.

## Unit tests

- Output validation: missing ingredient, extra ingredient, duplicate entry,
  bad enum, and out-of-range confidence are all rejected.
- Confidence gate: ≥0.85 approved, 0.60–0.84 pending, <0.60 rejected (planner
  defaults F9-D04).
- Cache-key stability: identical dish + ingredients + classifier version
  produce the same key; any change produces a different key.
- Terminology mapping: ESSENTIAL is the only role consumers treat as required.

## Contract tests

- Classifier adapter shape between the batch runner and fake/live providers.
- Feature 8 read boundary: approved labels, pending labels, and missing
  labels are distinguishable outcomes.
- `get_essential_optional` returns saved labels only and performs no provider
  call (asserted against the fake's call count).

## Component/integration tests

Use a disposable test database and a fake classifier:

- A staging snapshot with known recipes classifies to approved labels plus a
  coverage report matching the fake's outputs.
- Invalid model output lands in pending/rejected; the recipe is not approved.
- Provider outage mid-run leaves finished batches saved and the rest pending;
  a resumed run finishes without duplicate provider calls.
- Operator review decisions flip pending items to approved/rejected as
  `manual_review` without touching other labels.
- Ingredient search/detail consumption: fully approved recipes match
  confirmed; uncertain recipes (pending/rejected/missing) stay separate and
  are never confirmed matches; no classification call occurs during search.
- New snapshot reuses cache-key hits and only calls the provider for changed
  or new recipes.

## Browser journeys

1. Data-prep run → report shows coverage; promote snapshot.
2. Ingredient search → confirmed results use approved labels; uncertain
   recipes appear separately labelled.
3. Recipe detail (ingredient path) → You have / You need reflects approved
   essential labels only.

## Highest-risk cases

- Malformed model output silently becoming approved labels.
- Request-time classification sneaking back into search/detail paths.
- Cache reuse across a changed recipe, model, or prompt.
- Uncertain recipes ranking as confirmed matches.

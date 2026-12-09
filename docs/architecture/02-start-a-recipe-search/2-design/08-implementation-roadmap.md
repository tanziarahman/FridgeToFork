# Implementation Roadmap

**Status:** Draft for review. This roadmap is not approval to implement.

## Prerequisites and gates

| Gate | Needed before | Required outcome |
|---|---|---|
| Shared runtime | Any implementation | Select the project stack and reuse Feature 1's app/database/Docker foundation. If that foundation does not exist, complete its approved walking skeleton first. |
| Access and history policy | Protected submit/persistence | Sign-in is required by Feature 1; decide whether/how submitted search turns are recorded and the ordering with handoff. |
| Request abuse controls | Any dispatch | Approve explicit input ceilings and server-side per-account rate/concurrency plus global capacity controls. |
| Cuisine contract | Ingredient form | Feature 8 owns eligible options/validation; inspect the active catalogue, approve the minimum-count threshold, and bind choices to their snapshot version. |
| Search handoff contract | Integration | Confirm Feature 2's typed request matches the Feature 8 search-module interface. |
| Provider budget | Provider-backed search | Before such paths are enabled, approve input ceilings, per-account/global limits, per-request provider caps, redacted usage counters, and budget alerts with the owning feature. |

## Proposed vertical slices

### Slice 1 — Path selection and confirmation

- **Visible behavior:** user selects Recipe name or Ingredients, confirms, and
  sees the matching form; can go back before submitting.
- **Allowed boundaries:** Feature 2 UI state and path-selection view only.
- **Tests:** selection required; correct form follows confirmation; switching
  path clears path-specific text.
- **Done when:** both path choices and back/change behavior work without a new
  service or persistence mechanism.

### Slice 2 — Path-specific forms and validation

- **Visible behavior:** recipe-name form or comma-separated ingredient form;
  optional single-cuisine selector only for ingredients.
- **Allowed boundaries:** Feature 2 UI and shared request-validation contract.
- **Tests:** empty input, trimming, ingredient splitting, invalid cuisine, and
  incompatible fields.
- **Done when:** valid requests can be constructed and invalid requests cannot
  be submitted; cuisine options use the approved catalogue contract.

### Slice 3 — Structured submit and failure handling

- **Visible behavior:** Search sends a typed request, shows progress, prevents
  duplicate in-flight submits, and retains input after failure.
- **Allowed boundaries:** Feature 2 UI/request contract and existing Feature 1
  application orchestration, authentication, and conversation boundaries.
- **Tests:** request contract, required authorization, persistence behavior,
  downstream failures, retry/idempotency, and duplicate handling.
- **Done when:** success is acknowledged only at the approved handoff/persistence
  point, and errors remain distinguishable from no-match search results.

### Slice 4 — Search-module integration and browser verification

- **Visible behavior:** the selected path reaches the correct Feature 8 module;
  subsequent matching/results remain owned by their feature.
- **Allowed boundaries:** Feature 2-to-Feature 8 contract only; do not duplicate
  catalogue matching.
- **Tests:** integration with a test search module, then Docker browser journeys
  for both paths and their main error states.
- **Done when:** all required Docker tests pass and evidence is written to
  `5-results/`.

## Sequencing

Slices are serial: request validation precedes submission; submission contract
precedes Feature 8 integration. No parallel slices are proposed because the UI,
request contract, and error behavior share state.

Draft numbered slice documents are in
[`4-build/`](../4-build/00-roadmap.md). After owner approval and Gate 0, freeze
the exact file boundaries and Docker test commands there. Do not implement from
this design roadmap alone.

## Open items at this planning checkpoint

- Owner answers remain pending for conversation persistence, cuisine cutoff,
  request limits, exact handoff semantics, and draft recovery after reload.
- Project stack/runtime and provider budgets remain project/feature-level gates.
- Review dispositions are recorded; deferred findings and owner decisions must
  be resolved before approval. Implementation remains blocked.

# Domain Model

This is a logical contract layer, not a physical schema or framework type.

## `ToolCall`

| Field | Meaning | Rule |
|---|---|---|
| `tool` | One of the nine registry names | Enum; anything else is rejected before dispatch |
| `arguments` | Tool-specific structured arguments | Validated server-side against the tool's contract; raw user text is never passed through as arguments |
| `envelope_ref` | Feature 1 request envelope reference | Carries auth, conversation, idempotency, correlation, and generation ids; owned by Feature 1, referenced here |

The model may *propose* a call (via a validated intent); only the
orchestrator executes it. Clients and the model never address databases or
providers directly.

## `ToolResult`

| Field | Meaning | Rule |
|---|---|---|
| `status` | `SUCCESS`, `NO_MATCH`, `VALIDATION_ERROR`, `UNAUTHORIZED`, `PROVIDER_FAILURE`, `UNAVAILABLE`, `STALE` | Shared taxonomy across all nine tools |
| `data` | Tool payload (candidates, record, labels, links…) | Present only on `SUCCESS`; carries source/quality provenance from the owning feature |
| `reason` | Bounded machine-readable detail for non-success | Distinguishes e.g. weak-local vs provider-failure; safe to log |
| `revision_ref` | Preference revision / snapshot / generation the result belongs to | Stale results are discarded by Feature 1 |

## Structured intent

`SearchIntent` is the validated output of either Feature 2's typed forms
(no model involved) or the model's parsing of a free-form request. Fields
follow the owning features (path, dish name or ingredient names, optional
cuisine, Feature 3 preference reference). The orchestrator validates it
exactly like a typed submission; invalid or ambiguous intents produce a
clarification request or bounded validation error — never a best-guess
search with invented fields.

## Model boundary

- **May:** propose a structured intent; ask a clarification question; phrase
  an explanation/summary using only fields present in a `SUCCESS` result.
- **May not:** choose or reorder candidates, assert nutrition/diet/label
  status, invent substitutes, classifications, similar dishes, or links,
  or claim a tool succeeded when it did not.

## Invariants

1. Every user-visible recipe fact traces to a `SUCCESS` tool result.
2. Tool arguments are validated before execution; validation failure changes
   no state and calls no provider.
3. Typed-path requests never invoke the model for parsing.
4. `get_essential_optional` reads saved labels only (Feature 9); no tool
   generates data at request time except the approved web tools behind
   their own contracts.
5. Results bound to a superseded preference revision or generation are
   discarded (Features 1/3), whatever the model says about them.
6. One knowledge source per fact: ranking/status from search tools,
   records from Feature 8, labels from Feature 9, links from web tools.

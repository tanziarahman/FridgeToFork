# Feature 10 Implementation Gate Record

Recorded during the autonomous implementation session on 2026-12-24. The
project is non-production; demo gates replace production provider gates per
F10-D07 and the owner's instruction to implement the documented features
without production readiness.

## Gate 1 — Tool contracts (before Slice 2): closed

- Frozen in `src/fridge_to_fork/agent_tools/contracts.py`:
  - exactly nine tools (`ToolName` / `TOOL_NAMES`);
  - allow-listed per-tool argument models in `TOOL_ARGUMENT_MODELS`;
  - shared result taxonomy (`ToolStatus`: `SUCCESS`, `NO_MATCH`,
    `VALIDATION_ERROR`, `UNAUTHORIZED`, `PROVIDER_FAILURE`, `UNAVAILABLE`,
    `STALE`) with data allowed only on `SUCCESS`;
  - server-authored `RequestEnvelope` and `RevisionRef`.
- Dispatch validation and authorization occur in the registry before any
  implementation call (`ToolRegistry.dispatch`); oversized/malformed/mismatched
  results are rejected.
- Evidence: `tests/agent_tools/test_registry.py`.

## Gate 2 — Context and envelope (before Slice 3): closed

- Conversation context reuses Feature 1's bounded, conversation-scoped
  `ConversationService.build_context` (defaults: 8 messages, 4000 chars);
  other conversations are never included.
- The model boundary is interpretation and phrasing only:
  - free-form proposals validated against the same typed request contracts;
  - malformed/unknown-field proposals are validation errors with zero
    dispatches; ambiguous proposals request clarification with zero dispatches;
  - phrasing is sanitized and cannot assert links, rankings, nutrition/diet,
    or success on failed tool results; visible facts/links render only from
    successful tool results.
- Typed submissions never call the model.
- Evidence: `tests/agent_tools/test_model_boundary.py`,
  `tests/agent_tools/test_guardrail_scenarios.py`.

## Gate 3 — Demo providers (before Slice 5): closed

- Fakes retained by default for the non-production demo: `FakeLLM`,
  deterministic fake tool implementations (`agent_tools/fakes.py`), and fake
  external providers used through owner-feature ports in tests. No live keys
  are required or read by the routine test suite.
- Adapters delegate to owning Features 1/3/4/5/7/8/9 boundaries; no direct
  provider calls were added to the registry or orchestrator.
- Evidence: `tests/agent_tools/test_chains_integration.py` and
  [`../5-results/guardrail-scenario-evidence.md`](../5-results/guardrail-scenario-evidence.md).

## Design-change note (Slice 5)

No guardrail scenario required a design change outside Feature 10's existing
boundaries. The implementation uses the existing Feature 1 context bounds,
Feature 8 web validation/sanitization, and Feature 3 preference revision
semantics.

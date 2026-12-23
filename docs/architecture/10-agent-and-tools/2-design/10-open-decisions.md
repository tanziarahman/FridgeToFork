# Open Decisions Summary

The owner asked for no questions, so every item below carries a planner
decision (recorded in [`../3-decisions/01-planner-decisions.md`](../3-decisions/01-planner-decisions.md))
rather than a pending owner answer.

## Decisions taken by the planner

- **F10-D01 Placement:** contract layer inside Feature 1's monolith; no agent
  service or framework commitment (LangChain/Gemini remain candidates).
- **F10-D02 Tool registry:** exactly the overview's nine tools, each owned by
  its feature; server-side validation; model may only propose calls.
- **F10-D03 Model boundary:** intent proposal + clarification + phrasing from
  tool data only; never ranking, facts, or links. Typed paths skip parsing.
- **F10-D04 Deterministic chains:** fixed sequences per path; preference
  changes rerun tools with the new revision; web fallback only on genuine
  local dish miss.
- **F10-D05 Context safety:** bounded conversation-scoped context; tool/web
  content is untrusted bounded data; credentials never reach the model.
- **F10-D06 Errors:** one shared taxonomy; failures never render as empty
  successes; budgets/idempotency inherited from Features 1/5.
- **F10-D07 Fake-first:** fake LLM/tools for tests and default demo; live
  wiring optional server-side configuration.
- **F10-D08 Supersessions:** Feature 1's "create classification when absent"
  and the overview's request-time classification are superseded by
  Features 4/9 read-only labels.

## Still dependent on other features

- Feature 1's approved Gate 0 runtime, plus the still-open request envelope and
  conversation-context rules.
- Per-tool contracts frozen with Features 3–9 owners (Gate 1).

## Short open-items list

- Approve this design and the build plan; freeze the request/context and
  per-tool contracts.
- Freeze Gate 1 tool contracts; confirm Gate 2 context rules with Feature 1.
- Implement slices in order; no production-readiness gate exists for this
  project.

No application code, tests, Docker configuration, dependencies, commits, or
pushes are authorized by this design draft.

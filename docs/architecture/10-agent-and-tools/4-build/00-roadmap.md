# Feature 10 — Agent and Tool Responsibilities: Build Roadmap

> **Plan only.** Follow the FridgeToFork OpenCode instructions and Build
> Playbook. Do not write application code or tests until the design and this
> plan are approved and the gates required for a slice are closed. Run future
> checks in Docker. Do not commit or push.

**Goal:** Wire the single agent's nine tools behind validated contracts so
both search chains run deterministically and the model only interprets and
explains.

**Architecture:** Feature 1 executes turns (auth, conversation, envelope) in
the modular monolith. Feature 10 owns the tool registry, call/result
contracts, error taxonomy, chain sequences, and model boundary. Features 3–9
implement each tool. No agent service, framework, or container is added.

**Tech stack:** Not selected. Reuse Feature 1's stack/Docker runtime and its
LLM/web settings; do not assume a language, framework, agent library,
provider, test runner, image, port, or command.

**Spec:** [Feature 10 design](../2-design/README.md), especially the
[tool registry](../2-design/02-system-architecture.md),
[domain model](../2-design/03-domain-model.md),
[workflows](../2-design/04-workflows.md), and
[planner decisions](../3-decisions/01-planner-decisions.md).

**Plan status:** Planner-written draft. The owner asked for no questions and
confirmed this project will not go into production; production gates are
replaced with demo gates below. This roadmap is not implementation approval.

## Shared file-path contract

Paths under `src/` and `tests/` are logical boundaries only. Gate 0 freezes
exact filenames, extensions, and test commands after Feature 1's stack is
selected. Slice 1 verifies/reuses the shared foundation rather than
duplicating root Docker files.

## Global constraints

- Exactly nine tools; unknown tools/arguments are rejected before dispatch.
- Only successful tool results carry user-visible facts; the model never
  ranks, filters, or invents facts or links.
- Typed submissions never invoke model parsing.
- `get_essential_optional` reads saved labels; nothing classifies at request
  time (F10-D08).
- Web fallback fires only on a genuine local dish miss under existing
  budgets; preference-only no-match never triggers it.
- Preference changes rerun tools under the new revision; stale results are
  discarded.
- Context is bounded and conversation-scoped; tool/web text is untrusted.
- Fake LLM/tools in tests and by default; live wiring is optional
  server-side configuration.
- Use Docker from Slice 1 and write failure tests before success tests.

## Decision gates

| Gate | Needed before | Required outcome |
|---|---|---|
| **Gate 0 — Shared runtime** | Slice 1 | Approve/reuse Feature 1 stack, Docker foundation, test runner, exact paths, and commands (F10-D01). |
| **Gate 1 — Tool contracts** | Slice 2 | Freeze per-tool arguments/results and the error taxonomy with Features 3–9 owners (F10-D02/F10-D06). |
| **Gate 2 — Context and envelope** | Slice 3 | Confirm bounded conversation context, generation/idempotency handling, and phrasing-only model use with Feature 1 (F10-D03/F10-D05). |
| **Gate 3 — Demo providers** | Slice 5 | Live LLM/web keys wired server-side or fakes retained. No production provider gate (F10-D07). |

## Slice order, dependencies, and risk

| # | Slice | Visible result | Depends on | Risk |
|---|---|---|---|---|
| 1 | [Docker walking skeleton](01-slice-docker-walking-skeleton.md) | Shared app starts in Docker; one smoke test passes. | Gate 0 | Medium: shared runtime. |
| 2 | [Tool registry and deterministic dispatch](02-slice-tool-registry-and-dispatch.md) | Typed submission dispatches a validated fake-tool call and renders typed outcomes. | Slice 1; Gate 1 | High: contract shape travellers all features. |
| 3 | [Model interpretation and phrasing](03-slice-model-interpretation-and-phrasing.md) | Free-form request becomes a validated intent (or clarification); explanations use only tool fields. | Slice 2; Gate 2 | High: invented facts/links. |
| 4 | [Two-chain wiring to real tools](04-slice-two-chain-wiring.md) | Both chains run end-to-end through owning-feature adapters, incl. reruns and the one fallback trigger. | Slice 3; Gates 1–2 | Medium-high: cross-feature drift. |
| 5 | [Guardrail scenarios](05-slice-guardrail-scenarios.md) | Injection, stale, and failure scenarios behave safely; optional live model smoke check. | Slice 4; Gate 3 | Medium: adversarial content handling. |

## Parallelism

No slices are approved for parallel work initially: they share the registry,
envelope handling, and dispatch path. Slice boundaries are sequential by
design; adapter wiring inside Slice 4 follows already-frozen contracts.

## Verification contract

- Each slice: failure tests first, confirm the expected failure, implement the
  smallest behaviour, rerun focused tests, then the full Docker suite.
- Slice 1 establishes the actual focused/full test commands; until Gate 0 none
  is assumed.
- Use a disposable test database and fake LLM/tools; never live keys in
  routine tests.
- Assert call counts: zero model parses for typed paths, zero classifier calls
  at request time, zero web calls on preference-only no-match.
- Run browser journeys after Slice 5; save evidence under `5-results/`.

## Review focus

1. Model output inventing rankings, facts, substitutes, or links.
2. Tool/web text prompt-injecting intent, tool choice, or arguments.
3. Cross-conversation context or data leaking into a turn.
4. Failures narrated as empty successes; stale results shown as current.

## Approval gate

Review this roadmap and all five slices. Implementation needs design/plan
approval and the gates above — not production readiness, which is out of
scope.

## Open items at this planning checkpoint

- Approve the design and this plan; close Gate 0 (shared stack).
- Freeze Gate 1 contracts with Features 3–9; confirm Gate 2 with Feature 1.
- Decide at Slice 5 whether to wire a live model or retain fakes for the demo.

# Feature 2 — Start a Recipe Search: Build Roadmap

> **Plan only.** Follow the FridgeToFork OpenCode instructions and Build
> Playbook. Do not write application code or tests until the owner approves the
> Feature 2 design and this plan and closes the gates required for a slice. Run
> future checks in Docker. Do not commit or push.

**Goal:** Let a signed-in user choose a recipe-name or ingredients path, enter
the corresponding input, and submit a validated request through Feature 1's
existing application orchestration.

**Architecture:** Feature 2 adds the path UI and typed request contract to the
existing modular monolith. Feature 1 remains the owner of authentication,
orchestration, and conversations; Feature 8 remains the authority for cuisine
options and recipe search. No new service, database, worker, or cache is added.

**Tech stack:** Not selected. Do not assume a language, UI framework,
application framework, database engine, test runner, image, port, or command.

**Spec:** [Feature 2 design](../2-design/README.md), especially the
[domain model](../2-design/03-domain-model.md),
[boundary workflows](../2-design/04-workflows.md),
[guardrails](../2-design/05-guardrails-and-security.md),
[reliability](../2-design/06-reliability-and-scalability.md),
[testing strategy](../2-design/07-testing-strategy.md), and
[owner decisions](../3-decisions/02-owner-decisions.md).

**Plan status:** Draft for owner review. Feature 1's sign-in requirement is
inherited. The design and stack are not yet approved for implementation, and
owner answers remain pending.

## Shared file-path contract

Paths under `src/` and `tests/` below are logical boundaries only. Gate 0
freezes exact filenames, extensions, framework conventions, migration paths,
and test commands after the stack is approved. Do not invent stack-specific
paths to fill these gaps.

The root Docker files listed in Slice 1 belong to the shared Feature 1
application foundation. Create them once. If Feature 1's walking skeleton
exists by then, verify and reuse it rather than duplicating or replacing it.

## Global constraints

- Feature 1 owns the shared UI/application/database/Docker foundation,
  authentication, conversation ownership, and application orchestration.
- Feature 8 owns catalogue-backed cuisine options and recipe-search modules.
  Do not duplicate its matching, cuisine-count, or snapshot rules in Feature 2.
- Search requires a verified signed-in account; never fall back to guest or
  unscoped search.
- Recipe-name requests contain a recipe name only. Ingredient requests contain
  one or more comma-separated ingredient names and may include one cuisine.
- Require server-side path validation, explicit input ceilings, per-account
  request limits, a global capacity guard, and stable idempotency before
  dispatch.
- Tie a selected cuisine to the catalogue snapshot that supplied it. Reject a
  stale choice and retain the ingredient text.
- Conversation persistence and its ordering with search handoff follow
  Feature 1 and require the owner's answer to F2-D02.
- Provider-backed paths stay disabled until their per-request caps, budgets,
  usage counters, and alerts are approved with the provider-owning feature.
- Use Docker from the first implementation slice and write failure tests before
  success tests. Do not use production credentials or data in tests.
- No application code, tests, Docker configuration, dependencies, commits, or
  pushes are authorized by this plan.

## Decision gates

| Gate | Needed before | Required outcome |
|---|---|---|
| **Gate 0 — Shared runtime** | Slice 1 | Resolve project stack/runtime (F2-D10/F2-D12), select the test runner, and establish/reuse Feature 1's Docker app/database foundation and exact paths/commands. |
| **Gate 1 — UI behavior** | Slice 2 | Approve copy/accessibility, reload draft behavior (F2-D13), and full path-reset behavior (F2-D16). |
| **Gate 2 — Cuisine contract** | Slice 3 | Feature 8 exposes supported options with snapshot version; review real cuisine counts and answer F2-D06/F2-D09. |
| **Gate 3 — Submission contract** | Slice 4 | Answer F2-D02/F2-D03/F2-D05/F2-D08; agree persistence order, new-search behavior, terminal outcome, idempotency storage, and timeout semantics. |
| **Gate 4 — Abuse and provider controls** | Before any dispatch/provider-backed work | Approve numeric input ceilings, account/global limits, provider caps, metrics, and alerts (F2-D07/F2-D14/F2-D15). |
| **Gate 5 — Service targets** | Before production readiness | Agree workload, latency, availability, and concurrency targets (F2-D11). |

## Slice order, dependencies, and risk

| # | Slice | Visible result | Depends on | Risk |
|---|---|---|---|---|
| 1 | [Docker walking skeleton](01-slice-docker-walking-skeleton.md) | Shared app starts in Docker and one health/smoke test passes. | Gate 0; shared Feature 1 foundation | Medium: establishes runtime used by all features |
| 2 | [Path choice and entry forms](02-slice-path-choice-and-entry-forms.md) | User confirms a path and sees/uses the matching form with validation. | Slice 1, Gate 1 | Low-medium: shared UI state and reset behavior |
| 3 | [Catalogue-backed cuisine options](03-slice-cuisine-options.md) | Ingredient form offers valid cuisines or **Any**, tied to a snapshot. | Slice 2, Gate 2 | Medium: snapshot/version consistency |
| 4 | [Submit and hand off search](04-slice-submit-and-handoff.md) | Valid input is authenticated, deduplicated, and handed to the correct search module with clear progress/error behavior. | Slices 1–3, Gates 3–4 | High: privacy, persistence, retries, and cross-feature boundary |

## Parallelism

**No slices are marked safe to run in parallel.** Slice 2 creates UI state used
by Slice 3; both are needed before Slice 4 can build and submit the complete
request. Slice 1 establishes the shared runtime. Slices 3 and 4 also depend on
the Feature 8 catalogue and handoff contracts, respectively.

## Verification contract

- Each slice tests errors first, confirms the failing test fails for the right
  reason, then implements the smallest success path.
- For each slice, use the loop: write the listed failure test, run it and
  confirm the expected failure, implement the minimum behavior, rerun focused
  tests, then run the full Docker suite.
- Slice 1 establishes the actual Docker test service and focused/full test
  commands. Until Gate 0, no application command is assumed.
- Use an isolated disposable test database and fakes for identity/search
  boundaries. Never use production credentials or live provider calls in
  routine tests.
- Every error response must remain distinct from “no recipe matched.”
- Run focused tests after each slice, then the full Docker suite and browser
  journey after Slice 4. Record evidence under `5-results/`.
- The existing Feature 1 and Feature 8 boundaries must be reviewed; do not add
  a second app, database, agent, or search implementation.

## Review focus

1. Empty, whitespace-only, or mismatched path fields must not be submitted
   (Slices 2 and 4).
2. Missing/expired identity or a foreign conversation must not dispatch or leak
   history (Slice 4).
3. A cuisine made stale by snapshot promotion must be rejected and refreshed
   without losing ingredient text (Slice 3).
4. A timeout/retry or persistence failure must not duplicate a turn or search
   dispatch (Slice 4).
5. App/database/catalogue/provider failure must not be presented as an empty
   successful search (Slices 1, 3, and 4).

## Approval gate

Review this roadmap and all four numbered slice documents. The design and plan
must be explicitly approved, and the gates required for the first slice must
be closed, before implementation. This roadmap is not implementation approval.

## Open items at this planning checkpoint

- Confirm Feature 2 design and project stack; establish/reuse the shared Docker
  walking skeleton.
- Resolve owner decisions F2-D02–F2-D16 as required by the slice gates; F2-D01
  is inherited from Feature 1 and already resolved.
- Approve the Feature 8 cuisine and search-handoff contracts.
- Implementation remains blocked until the owner approves the design and plan.

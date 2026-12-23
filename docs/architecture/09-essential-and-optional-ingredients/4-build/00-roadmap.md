# Feature 9 — Essential and Optional Ingredients: Build Roadmap

> **Plan only.** Follow the FridgeToFork OpenCode instructions and Build
> Playbook. Do not write application code or tests until the design and this
> plan are approved and the gates required for a slice are closed. Run future
> checks in Docker. Do not commit or push.

**Goal:** Label every recipe ingredient ESSENTIAL or OPTIONAL, once and
offline, so ingredient search and recipe details compare users' ingredients
honestly.

**Architecture:** Feature 9 owns the classification contract and quality
gates. Feature 8's one-shot `data-prep` job executes batches and stores
snapshot-bound labels. Features 4/7 read saved labels only — classification
never happens at request time. No new service, worker, cache container, or
review UI is introduced.

**Tech stack:** Reuse Feature 1 Gate 0's approved Python 3.12, FastAPI/Uvicorn,
PostgreSQL 16, pytest, and Docker runtime. Feature 9 runs its offline batch in
Feature 8's `data-prep` process; the classifier provider remains optional/open.

**Spec:** [Feature 9 design](../2-design/README.md), especially the
[domain model](../2-design/03-domain-model.md),
[workflows](../2-design/04-workflows.md), and
[planner decisions](../3-decisions/01-planner-decisions.md).

**Plan status:** Planner-written draft. The owner asked for no questions and
confirmed this project will not go into production; production gates are
replaced with demo gates below. This roadmap is not implementation approval.

## Shared file-path contract

Paths under `src/` and `tests/` are logical boundaries only. Gate 0 approves
the runtime and Docker test commands; feature module paths remain to be agreed.
Reuse Feature 1/8's foundation rather than duplicating root Docker files.

## Global constraints

- Classification runs only in offline `data-prep` batches — never during a
  search or detail request.
- One vocabulary: ESSENTIAL (= required/main) vs OPTIONAL.
- Accept model output only when every ingredient is labelled exactly once
  with a valid role and in-range confidence; one bounded retry, then review.
- Only `approved` labels support confirmed matches; pending/rejected/missing
  makes a recipe uncertain, shown separately by consumers.
- Labels bind to snapshot version + classifier version; identical recipes
  reuse labels via the cache key across snapshots.
- Batches are dry-run-first, bounded, resumable, and idempotent.
- Send only dish name + ingredient names to the classifier; its key lives
  only in the data-prep environment. Tests use a fake; no live calls in CI.
- A snapshot may promote with partial coverage; the report must state it.
- Use Docker from Slice 1 and write failure tests before success tests.

## Decision gates

| Gate | Needed before | Required outcome |
|---|---|---|
| **Gate 0 — Shared runtime** | All slices | Closed: reuse Feature 1's approved runtime, Docker foundation, test runner, and commands. |
| **Gate 1 — Classification contract** | Slice 2 | Freeze input/output shape, validation, owner-approved thresholds (F9-D04), cache key, and label storage with Feature 8. |
| **Gate 2 — Consumption contract** | Slice 4 | Confirm Features 4/7 read approved labels and keep uncertain recipes separate; `get_essential_optional` never calls a model. |
| **Gate 3 — Demo provider** | Slice 5 | Live classifier key/model wired in data-prep only, or fake retained. No production provider gate. |

## Slice order, dependencies, and risk

| # | Slice | Visible result | Depends on | Risk |
|---|---|---|---|---|
| 1 | [Reuse runtime and `data-prep` entry](01-slice-docker-walking-skeleton.md) | Feature 9 classification is wired into Feature 8's existing `data-prep` process; shared Docker checks remain green. | Closed Gate 0 | Low-medium: shared boundary. |
| 2 | [Offline classification run](02-slice-offline-classification-run.md) | Operator runs a batch over a staging snapshot and sees a coverage report. | Slice 1; Gate 1 | High: batch correctness and cost control. |
| 3 | [Confidence gate and operator review](03-slice-confidence-gate-and-review.md) | Uncertain labels wait in a report; operator decisions finalize them. | Slice 2; Gate 1 | Medium-high: silent acceptance of bad output. |
| 4 | [Search and detail consumption](04-slice-search-and-detail-consumption.md) | Ingredient search/detail use saved labels; uncertain recipes stay separate. | Slice 3; Gate 2 | High: request-time classification must not creep back. |
| 5 | [Live provider and cache reuse](05-slice-live-provider-and-cache-reuse.md) | Real classifier runs in data-prep; new snapshots reuse unchanged labels. | Slices 2–3; Gate 3 | Medium: spend, key handling, stale-cache reuse. |

## Parallelism

No slices are approved for parallel work initially: they share the batch
runner, label store, and report. Slice 5 depends on the stable contract from
Slices 2–3 and stays last.

## Verification contract

- Each slice: failure tests first, confirm the expected failure, implement the
  smallest behaviour, rerun focused tests, then the full Docker suite.
- Reuse the focused/full Docker commands recorded in Feature 1 Gate 0.
- Use a disposable test database and a fake classifier; never live provider
  keys in routine tests.
- Prove with call-count assertions that search/detail paths make zero
  classifier calls.
- Save run/report evidence under `5-results/` after Slice 5.

## Review focus

1. Malformed or low-confidence output becoming approved silently.
2. Classification triggered from a user request path.
3. Cache reuse for a changed recipe/model/prompt.
4. Uncertain recipes ranking as confirmed matches.

## Approval gate

Review this roadmap and all five slices. Implementation needs design/plan
approval and the gates above — not production readiness, which is out of
scope.

## Open items at this planning checkpoint

- Approve the design and this plan; close the Feature 8/4/7 contracts.
- Freeze Gate 1 with Feature 8; confirm Gate 2 with Features 4/7.
- After the first report, inspect pending/rejected counts. F9-D04 thresholds
  remain as owner-approved unless the owner explicitly approves a change.

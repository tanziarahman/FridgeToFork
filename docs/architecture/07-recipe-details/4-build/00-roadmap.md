# Feature 7 — Recipe Details and Related Content: Build Roadmap

> **Plan only.** Follow the FridgeToFork OpenCode instructions and Build
> Playbook. Do not write application code or tests until the design and this
> plan are approved and the gates required for a slice are closed. Run future
> checks in Docker. Do not commit or push.

**Goal:** Turn a selected search result into a complete recipe page — summary,
ingredients, steps, nutrition, ingredient comparison with substitutions, and
optional related content.

**Architecture:** Feature 1 owns authorization, UI routing, and selection-handle
resolution. Feature 8 owns the authoritative recipe record and read model.
Feature 7 owns detail assembly, You have / You need comparison, substitution
lookup, and related content. No new service, database, cache, worker, or
provider is introduced.

**Tech stack:** Not selected. Reuse Feature 1's approved stack and Docker
runtime; do not assume a language, framework, database engine, test runner,
image, port, or command.

**Spec:** [Feature 7 design](../2-design/README.md), especially the
[domain model](../2-design/03-domain-model.md),
[workflows](../2-design/04-workflows.md), and
[planner decisions](../3-decisions/01-planner-decisions.md).

**Plan status:** Planner-written draft. The owner asked for no questions and
confirmed this project will not go into production; production gates are
therefore replaced with demo gates below. This roadmap is not implementation
approval.

## Shared file-path contract

Paths under `src/` and `tests/` are logical boundaries only. Gate 0 freezes
exact filenames, extensions, and test commands after Feature 1's stack is
selected. Slice 1 verifies/reuses the shared Feature 1 foundation rather than
duplicating root Docker files.

## Global constraints

- Feature 7 stores nothing: no detail cache, favourites, or result copies.
- The client sends only the opaque selection handle; Feature 1 resolves and
  authorizes it server-side.
- Display only the record Feature 8 returns for the resolved selection.
- Nutrition keeps Feature 8's KNOWN/ESTIMATED/UNAVAILABLE status; unavailable
  is never 0.
- You have / You need appears only for ingredient searches; **need** is
  missing required/main ingredients only.
- Substitutes and links come only from tools; the model never invents them.
- Related content is optional and capped at two articles and two videos.
- Images come only from validated references; otherwise a placeholder.
- Use Docker from Slice 1 and write failure tests before success tests. Use
  fakes for identity, catalogue, web, and related-content boundaries.

## Decision gates

| Gate | Needed before | Required outcome |
|---|---|---|
| **Gate 0 — Shared runtime** | Slice 1 | Approve/reuse Feature 1 stack, Docker foundation, test runner, exact paths, and commands. |
| **Gate 1 — Detail contracts** | Slice 2 | Freeze Feature 6→7 selection-handle resolution (F6-D09/F7-D07) and Feature 8's read model. |
| **Gate 2 — Display statuses** | Slice 2 | Agree the nutrition-status vocabulary and missing-field display (F7-D03). |
| **Gate 3 — Demo tooling** | Slices 3/5 | Confirm the curated substitution table exists and related-content tools are faked or optionally wired (F7-D04/F7-D05/F7-D08). No production provider gate. |

## Slice order, dependencies, and risk

| # | Slice | Visible result | Depends on | Risk |
|---|---|---|---|---|
| 1 | [Docker walking skeleton](01-slice-docker-walking-skeleton.md) | Shared app starts in Docker; one smoke test passes. | Gate 0 | Medium: shared runtime. |
| 2 | [Local recipe detail](02-slice-local-recipe-detail.md) | Selecting a local result opens summary, ingredients, steps, and nutrition. | Slice 1; Gates 1–2 | Medium: wrong-record and missing-data display. |
| 3 | [Ingredient comparison and substitutions](03-slice-ingredient-compare-and-substitutions.md) | Ingredient-path detail shows You have / You need and tool substitutes. | Slice 2; Gate 3 | Medium: comparison correctness. |
| 4 | [Web recipe detail](04-slice-web-recipe-detail.md) | Web selection opens a **From the web** detail or safely returns to results. | Slice 2; Gate 1 | Medium-high: source/expiry mix-ups. |
| 5 | [Related content](05-slice-related-content.md) | Detail page optionally shows up to 2 articles and 2 videos. | Slice 2; Gate 3 | Low: optional garnish; must not break the page. |

## Parallelism

No slices are approved for parallel work initially: they share the detail view
and selection contract. After Slice 2 freezes that contract, Slices 3 and 4 may
run in parallel only with disjoint files and no shared database/provider state;
Slice 5 stays last because it decorates the finished page.

## Verification contract

- Each slice: failure tests first, confirm the expected failure, implement the
  smallest behaviour, rerun focused tests, then the full Docker suite.
- Slice 1 establishes the actual focused/full test commands; until Gate 0 none
  is assumed.
- Use a disposable test database and fake identity/catalogue/web boundaries.
- Run browser journeys after Slice 5 and save evidence under `5-results/`.

## Review focus

1. Wrong recipe, wrong source, or another conversation's selection opens.
2. Estimated/missing nutrition presented as exact or zero.
3. Invented links or substitutes reaching the page.
4. A stale/expired selection discarding the preserved result list.

## Approval gate

Review this roadmap and all five slices. Implementation needs design/plan
approval and the gates above — not production readiness, which is out of scope.

## Open items at this planning checkpoint

- Approve the design and this plan; close Gate 0 (shared stack).
- Freeze Gate 1 contracts with Features 6 and 8; close Gate 2 with Feature 8.
- Provide the small curated substitution table for Slice 3 (Gate 3).

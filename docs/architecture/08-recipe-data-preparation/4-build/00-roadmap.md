# Recipe Data Preparation Implementation Plan

> **For agentic workers:** Follow the FridgeToFork OpenCode instructions and Build Playbook. This is a plan only; do not write application code or tests until the owner explicitly approves the full design and plan. Run future checks in Docker. Do not commit or push.

**Goal:** Prepare a trustworthy, versioned recipe catalog and use it to answer dish, available-main-ingredient, and explicitly requested nutrition searches, with safe web fallback and background nutrition enrichment.

**Architecture:** Extend Feature 1's modular monolith with recipe-data, catalog/search, quality-gate, and enrichment modules. Search a reviewed immutable snapshot first; keep USDA lookups asynchronous and store approved results in snapshot-bound overlays.

**Tech Stack:** Not selected. Gate 0 must settle language/runtime, application framework, database engine, test runner, images, and ports before the walking skeleton is implemented.

**Spec:** [Feature 8 design](../2-design/README.md), especially [system architecture](../2-design/02-system-architecture.md), [domain model](../2-design/03-domain-model.md), [workflows](../2-design/04-workflows.md), [guardrails](../2-design/06-guardrails-and-reliability.md), and [open decisions](../2-design/09-open-decisions.md).

**Plan status:** Draft for review. Option B and the strict hard-nutrition gate are selected, but the complete design is still awaiting owner approval.

## File-path contract

The root Docker files named in Slice 1 follow the Build Playbook. Paths such
as `src/catalog/` and `tests/catalog/` are logical file boundaries only;
Gate 0 freezes exact filenames, extensions, migration paths, and focused test
commands after the owner selects the stack. Do not invent a framework or
package command to fill those gaps.

## Global Constraints

- Feature 1 owns the shared UI, authentication, conversation state, and Docker/app/database foundation. Reuse it; do not create a second app or database service for Feature 8.
- Slice 1 must prove the shared stack in Docker. If Feature 1's walking skeleton already exists, extend/verify it rather than duplicating root Docker files.
- Treat `recipe-data/` source files as read-only inputs. Do not rewrite or overwrite the user's current datasets/cache in place.
- The candidate `recipes_with_nutrients.csv` is not production-ready until cache/export lineage and quality gates pass.
- Use `Srno`, not recipe title, as the stable source recipe identity.
- Normal searches use the active validated snapshot. Do not call USDA synchronously in the user request path.
- USDA enrichment is triggered only for an explicit nutrition request with missing data, runs in the background, and is cached only after the quality process.
- Hard nutrition matches require known ingredient quantities, approved USDA mappings, valid servings, required nutrient values, and no unresolved quality flags. Unknown/assumed/uncertain data may be shown only as a disclosed estimate or near-miss.
- Preserve source URL, USDA/FDC match provenance, transformation version, and quality status.
- Do not add allergy/health-condition filtering; it is out of scope.
- No stack-specific file extensions, test commands, service images, or provider names are assumed before Gate 0.
- No code, tests, or runtime configuration are authorized by this plan.

## Decision Gates

| Gate | Needed before | Required decisions/evidence |
|---|---|---|
| **Gate 0 — Shared runtime** | Slice 1 | Approved language/runtime, UI/app framework, DB engine, test runner, Docker images, and local port contract. Reuse Feature 1's base if built. |
| **Gate 1 — Data bundle** | Slice 2 | Source license/attribution, one canonical input bundle, reconcile the stale cache/export mismatch, identify outliers to repair/quarantine, and choose snapshot/version naming. |
| **Gate 2 — Match/role quality** | Slice 4 | Approved ingredient-to-FDC mapping process and main/optional classification method/review threshold. Score alone is never approval. |
| **Gate 3 — Nutrition eligibility** | Slice 5 | Calibrate plausible-quantity bounds, nutrient-specific missing/zero rules, and warning disposition. Owner-approved baseline exclusions remain fixed. |
| **Gate 4 — Provider/runtime limits** | Slices 6–7 | USDA, web-search, and optional classifier providers/terms; shared API quota scope; cost and per-request caps; permitted web-cache policy. |

## Slice Order, Risk, Dependencies, and Parallelism

| # | Slice | Visible result | Depends on | Risk |
|---|---|---|---|---|
| 1 | [Docker walking skeleton](01-slice-docker-walking-skeleton.md) | Minimal app health result plus one passing Docker smoke test. | Gate 0; reuse Feature 1 base. | Medium: shared setup contract. |
| 2 | [Import and quality report](02-slice-import-and-quality-report.md) | Owner sees a versioned snapshot report; a valid snapshot can be explicitly promoted. | Slice 1, Gate 1. | Highest data-integrity risk. |
| 3 | [Local dish search and detail](03-slice-local-dish-search.md) | A named dish returns local candidates; selecting one shows recipe details. | Slice 2. | Medium. |
| 4 | [Main-ingredient search](04-slice-main-ingredient-search.md) | Available ingredients return full/partial main-ingredient matches and missing items. | Slice 2, Gate 2. | High: normalization and classification quality. |
| 5 | [Nutrition display and filtering](05-slice-nutrition-search.md) | Optional nutrition display; explicit numeric/qualitative requests return reliable matches or disclosed near-misses. | Slices 2–4, Gate 3. | High: data correctness. |
| 6 | [Background USDA enrichment](06-slice-background-enrichment.md) | Missing nutrition is checked asynchronously and becomes available to future searches only after quality approval. | Slice 5, Gate 4. | High: API quotas, stale/concurrent jobs. |
| 7 | [Web fallback and permitted cache](07-slice-web-fallback.md) | No qualifying local match invokes safe web search and returns validated, source-tagged candidates. | Slices 3–6, Gate 4. | High: untrusted content, costs, and rights. |

### Parallel work

**Slices 3 and 4 can run in parallel after Slice 2**, once the read-only
catalog/candidate contract is frozen and Gate 2 is closed. They have separate
dish-search/detail and ingredient-role/search modules; both read the immutable
catalog and must not change its schema. If their implementation would touch a
shared result component or repository contract, run them serially instead.

All other slices are serial by default: S1/S2 establish shared state, S5
consumes both search paths, S6 changes nutrition availability/quality, and S7
integrates both local fallback paths with external data.

## Verification Contract

- Each slice writes error-path tests first, proves the failure, then adds its
  smallest visible success path.
- Slice 1 freezes the test runner and in-Docker focused-test command. Until
  then, no application test command is assumed.
- Use test doubles for USDA, classifier, web, and LLM providers; never use
  production API credentials in routine tests.
- Run focused tests, then the full Docker suite and browser journey at the
  end. Record evidence in the feature's results area.
- Specialist reviews: security for web/USDA/provider boundaries; database for
  snapshots, overlays, and jobs; cost review before enabling provider spend.

## Approval Gate

Review this roadmap and all seven slice documents. No implementation starts
until the owner explicitly approves the full Feature 8 design and this plan,
and the gates required for the first slice are closed.

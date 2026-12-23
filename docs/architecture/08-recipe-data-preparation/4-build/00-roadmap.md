# Recipe Data Preparation Implementation Plan

> **For agentic workers:** Follow the FridgeToFork OpenCode instructions and Build Playbook. The owner approved this plan on 2026-12-23. Do not write application code or tests until the gates required for that slice are closed. Run future checks in Docker. Do not commit or push.

**Goal:** Prepare a trustworthy, versioned recipe catalog and use it to answer dish, available-main-ingredient, and explicitly requested nutrition searches, with safe web fallback and background nutrition enrichment.

**Architecture:** Extend Feature 1's modular monolith with recipe-data, catalog/search, quality-gate, and enrichment modules. Search a reviewed immutable snapshot first; keep USDA lookups asynchronous and store approved results in snapshot-bound overlays.

**Tech Stack:** Reuse the approved Feature 1 Gate 0 runtime: Python 3.12,
FastAPI/Uvicorn, PostgreSQL 16, pytest, and Docker Compose. The UI framework
and external providers remain open. The shared walking skeleton already exists.

**Spec:** [Feature 8 design](../2-design/README.md), especially [system architecture](../2-design/02-system-architecture.md), [domain model](../2-design/03-domain-model.md), [workflows](../2-design/04-workflows.md), [guardrails](../2-design/06-guardrails-and-reliability.md), and [open decisions](../2-design/09-open-decisions.md).

**Plan status:** Owner-approved for implementation planning on 2026-12-23.
Gate 1 is closed. Gate 2 policy and role thresholds are owner-approved, while
FDC mapping and classifier method/provider remain gated; Features 8/9
classification thresholds are recorded in the Feature 9 decisions.

## File-path contract

The root Docker files named in Slice 1 belong to Feature 1 and already exist.
Paths such as `src/catalog/` and `tests/catalog/` are logical feature
boundaries; use the approved Python runtime and existing Docker test commands.
Do not duplicate the shared Docker/app/database/test foundation.

## Global Constraints

- Feature 1 owns the shared UI, authentication, conversation state, and Docker/app/database foundation. Reuse it; do not create a second app or database service for Feature 8.
- Reuse Feature 1's verified shared foundation; do not recreate its Docker,
  app, database, or test services.
- Treat `recipe-data/` source files as read-only inputs. Do not rewrite or overwrite the user's current datasets/cache in place.
- The candidate `recipes_with_nutrients.csv` is not trusted for the demo until
  cache/export lineage and quality gates pass.
- Use `Srno`, not recipe title, as the stable source recipe identity.
- Normal searches use the active validated snapshot. Do not call USDA synchronously in the user request path.
- USDA enrichment is triggered only for an explicit nutrition request with missing data, runs in the background, and is cached only after the quality process.
- Hard nutrition matches require known ingredient quantities, approved USDA mappings, valid servings, required nutrient values, and no unresolved quality flags. Unknown/assumed/uncertain data may be shown only as a disclosed estimate or near-miss.
- Preserve source URL, USDA/FDC match provenance, transformation version, and quality status.
- Do not add allergy/health-condition filtering; it is out of scope.
- No additional service images or provider names are assumed; use Gate 0's
  approved runtime and existing Docker commands.
- No code, tests, or runtime configuration are authorized by this plan.

## Decision Gates

| Gate | Needed before | Required decisions/evidence |
|---|---|---|
| **Gate 0 — Shared runtime** | All slices | Closed: reuse Feature 1's approved language/runtime, application framework, database, test runner, Docker images, and local port contract. The UI framework remains open. |
| **Gate 1 — Data source** | Slice 2 | **Closed:** local demo use is owner-approved; `IndianFoodDatasetCSV.csv` is authoritative for recipe identity/content; derived files stay read-only candidates; no public redistribution. Slice 2 must report cache/export differences, outliers, and missing translated ingredients before any snapshot promotion. |
| **Gate 2 — Match/role quality** | Slice 4 | Feature 8/9 implements `ESSENTIAL`/`OPTIONAL` with `approved`/`pending_review`/`rejected`; only approved labels support confirmed matches. F9-D04 thresholds are owner-approved; FDC mapping and classifier method/provider remain separately gated. |
| **Gate 3 — Nutrition eligibility** | Slice 5 | Calibrate plausible-quantity bounds, nutrient-specific missing/zero rules, and warning disposition. Owner-approved baseline exclusions remain fixed. |
| **Gate 4 — Provider/runtime limits** | Slices 6–7 | USDA, web-search, and optional classifier providers/terms; shared API quota scope; cost and per-request caps; permitted web-cache policy. |

## Slice Order, Risk, Dependencies, and Parallelism

| # | Slice | Visible result | Depends on | Risk |
|---|---|---|---|---|
| 1 | [Add Feature 8 package to shared app](01-slice-docker-walking-skeleton.md) | **Complete:** importable Feature 8 package; existing Docker health/test checks remain green. | Closed Gate 0. | Low: no new runtime. |
| 2 | [Import and quality report](02-slice-import-and-quality-report.md) | **Implemented:** versioned import, durable quality reports, and explicit atomic promotion; rejected/incomplete runs cannot activate. | Slice 1, Gate 1. | Highest data-integrity risk. |
| 3 | [Local dish search and detail read](03-slice-local-dish-search.md) | A named dish query returns local candidates and the authoritative read data used by the detail flow. | Slice 2. | Medium. |
| 4 | [Feature 4 catalogue provider](04-slice-main-ingredient-search.md) | Feature 8 implements `Feature8CatalogPort.query_ingredient_candidates` using Feature 4's typed request/result contract. | Slice 2, Feature 4 Slice 1, Gate 2. | High: stale snapshots, uncertain roles, and status fidelity. |
| 5 | [Nutrition display and filtering](05-slice-nutrition-search.md) | Optional nutrition display; explicit numeric/qualitative requests return reliable matches or disclosed near-misses. | Slices 2–4, Gate 3. | High: data correctness. |
| 6 | [Background USDA enrichment](06-slice-background-enrichment.md) | Missing nutrition is checked asynchronously and becomes available to future searches only after quality approval. | Slice 5, Gate 4. | High: API quotas, stale/concurrent jobs. |
| 7 | [Web fallback and permitted cache](07-slice-web-fallback.md) | Dish-name search with no plausible local dish candidate may invoke safe web search and return validated, source-tagged candidates. | Slices 3–6, Gate 4. | High: untrusted content, costs, and rights. |

### Parallel work

Slices 3 and 4 may proceed independently after Slice 2 if their files remain
disjoint. Feature 4 Slice 2 depends on Feature 8 Slice 4 and Gate 2. Feature 8
provides catalogue data; Feature 4 owns ingredient comparison/ranking. Do not
implement a second ingredient-search query/ranker inside Feature 8.

All other slices are serial by default: S1/S2 establish shared state, S5
consumes both search paths, S6 changes nutrition availability/quality, and S7
integrates both local fallback paths with external data.

## Verification Contract

- Each slice writes error-path tests first, proves the failure, then adds its
  smallest visible success path.
- Reuse Feature 1 Gate 0's test runner and focused/full Docker commands.
- Use test doubles for USDA, classifier, web, and LLM providers; never use
  production API credentials in routine tests.
- Run focused tests, then the full Docker suite and browser journey at the
  end. Record evidence in the feature's results area.
- Specialist reviews: security for web/USDA/provider boundaries; database for
  snapshots, overlays, and jobs; cost review before enabling provider spend.

## Approval Gate

The owner approved this roadmap and design on 2026-12-23. Close each
slice-specific gate before beginning that slice. Approval does not waive data
rights, quality, provider, or cost decisions.

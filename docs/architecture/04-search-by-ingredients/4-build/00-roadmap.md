# Feature 4 — Search by Ingredients Build Roadmap

> **Approved plan.** Do not write application code or tests until the required
> cross-feature contracts for the slice are closed. Use the existing Docker
> runtime. Do not commit or push.

**Goal:** Return accurate, ranked local recipes for a user's available
ingredients, including full/partial status, missing essential ingredients,
and explicit outcomes for unknown input and uncertainty.

**Architecture:** Feature 8 supplies canonicalized inputs, cuisine/snapshot
validation, prepared ingredient roles, and preference-filter evidence. Feature
4 compares ingredients and ranks candidates. Feature 6 displays them. Feature
4 adds no storage or service.

**Tech stack:** Reuse the approved Python 3.12, FastAPI/Uvicorn, PostgreSQL 16,
pytest, and Docker Compose foundation from Feature 1 Gate 0. The UI framework
and external providers remain open and are not Feature 4 blockers.

**Spec:** [Feature 4 design](../2-design/README.md), [owner decisions](../3-decisions/01-owner-decisions.md), and the Feature 8 catalogue/quality design.

## Global constraints

- Feature 8 owns canonical data, prepared roles, cuisine/snapshot validity,
  preference filtering, and evidence.
- Feature 4 owns ingredient comparison, full/partial classification, ranking,
  and missing-essential details.
- Feature 6 owns presentation; it must not recalculate matches or reorder.
- Optional ingredients are never required or reported missing.
- Uncertain roles are not confirmed matches.
- Ingredient search is local-only; preference-only no-match never triggers web
  fallback.
- Reuse Feature 1 auth, request generation, idempotency, rate limits, Docker
  services, and test profile.
- Do not add a database, service, worker, cache, or provider integration.
- No code, tests, production SLOs, backup/restore work, commits, or pushes are
  authorized by this plan.

## Gates

| Gate | Needed before | Required outcome |
|---|---|---|
| **Gate 0 — Shared runtime** | All slices | Closed: reuse Feature 1's approved Docker/app/database/test foundation. |
| **Gate 1 — Catalogue contract** | Slice 1 | Closed for the Feature 4 consumer shape in `ingredient_search/contracts.py`; Feature 8 must implement `Feature8CatalogPort` against it before integration. |
| **Gate 2 — Role evidence** | Slice 2 | Closed at the policy level: F9-D04 thresholds are owner-approved; only Feature 8/9 `approved` role labels count as confirmed. Feature 8 must expose the role/review state in its provider response. |
| **Gate 3 — Preference outcomes** | Slice 3 | Closed for strict-filter/no-match behavior: preference misses remain distinct from cuisine misses and estimates never satisfy strict calorie limits. Soft-goal ranking remains deferred until Feature 8 supplies a comparable signal under F3-D18. |
| **Gate 4 — Consumer contract** | Slice 4 | Features 1/2/6 agree request, result, correction/no-match, pagination, and candidate-selection behavior. |

## Slices

| # | Slice | Result | Depends on | Risk |
|---|---|---|---|---|
| 1 | [Catalogue query contract](01-slice-catalogue-query-contract.md) | Complete: Feature 4 has a validated typed request/result boundary and adapter; Feature 8 can implement against it. | Feature 4-side Gates 1 and 3 closed | High: stale/invalid context and contract drift |
| 2 | [Ingredient comparison and ranking](02-slice-ingredient-comparison-and-ranking.md) | Complete: full and partial matches rank by ingredient fit with correct missing-essential details. | Slice 1, role-policy Gate 2 closed | High: false confirmed matches |
| 3 | [Unknown input and no-match outcomes](03-slice-unknown-input-and-no-match.md) | Complete: unknown terms, cuisine no-match, preference no-match, uncertainty, and failures map to distinct actions. | Slices 1–2, Gate 3 | Medium-high: misleading status or silent broadening |
| 4 | [Feature 1/2/6 integration](04-slice-search-flow-integration.md) | The signed-in ingredient flow returns ranked candidates to Feature 6 and honors idempotency/generation behavior. | Slices 1–3, Gate 4 | High: boundary and stale-result behavior |

No slice creates a separate app or walking skeleton; Feature 1's shared
foundation already exists. Implement slices serially until shared contracts
and file ownership are frozen.

## Verification

For each slice, add error-path tests first, prove the intended failure, then
implement the smallest behavior and run focused tests followed by the full
Docker test suite. Use faked Feature 1/2/6/8/9 boundaries and the isolated test
database. After Slice 4, run the ingredient-search browser journey and save
evidence under `5-results/`.

## Approval gate

The owner approved the design and roadmap on 2026-12-23. Slices 1–3 are
implemented test-first (contracts/adapter, matcher/ranker, outcome mapping).
Feature 8 must adopt the provider port, and Slice 4 still requires its
cross-feature Gate 4 before integration.

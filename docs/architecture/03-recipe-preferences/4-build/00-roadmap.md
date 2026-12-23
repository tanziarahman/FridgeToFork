# Feature 3 — Recipe Preferences Build Roadmap

> **Plan only.** Follow the FridgeToFork OpenCode instructions and Build
> Playbook. Do not write application code or tests until the owner approves the
> design and this plan and closes the gates required for a slice. Run future
> checks in Docker. Do not commit or push.

**Goal:** Capture conversation-scoped diet and nutrition preferences, apply
them consistently to recipe searches, and let users choose whether to relax a
strict filter when no candidates qualify.

**Architecture:** Feature 1 owns the UI, authentication, conversation
persistence, orchestration, and request generations. Feature 3 owns the typed
preference contract and its validation/update policy. Feature 8 applies
preferences to authoritative recipe and quality data; Features 4/5 preserve
that evidence and Feature 6 displays it. No new service, database, cache,
worker, or provider is introduced.

**Tech stack:** Reuse the approved Feature 1 Gate 0 runtime: Python 3.12,
FastAPI/Uvicorn, PostgreSQL 16, pytest, and the shared Docker services. The UI
framework and external providers remain open.

**Spec:** [Feature 3 design](../2-design/README.md), especially the
[system architecture](../2-design/02-system-architecture.md),
[domain model](../2-design/03-domain-model.md),
[workflows](../2-design/04-workflows.md),
[guardrails](../2-design/05-guardrails-and-security.md),
[testing strategy](../2-design/07-testing-strategy.md),
[open decisions](../2-design/10-open-decisions.md), and
[owner decisions](../3-decisions/01-owner-decisions.md).

**Plan status:** Draft for owner review. The feature behavior is recorded, but
the design is not marked approved. Diet verification, exact shared-contract
fields, request limits, and Feature 1 lifecycle choices remain open. The
Feature 8 fallback and estimated-calorie rules are resolved and must be
reflected in its documents. This roadmap is not implementation approval.

## Shared file-path contract

Paths under `src/` and `tests/` below are logical boundaries only. Gate 0
approves the runtime and shared Docker commands; feature-specific filenames
and framework conventions remain to be agreed. Do not duplicate root Docker
files or the shared test profile.

Feature 3 reuses Feature 1's shared runtime. Slice 1 must verify and extend that
foundation rather than duplicate root Docker files, app/database services, or
test profiles.

## Global constraints

- Feature 1 owns authentication, conversation ownership/persistence, UI,
  orchestration, and request/search generations.
- Feature 3 owns preference definitions, strict-versus-soft semantics,
  validation, partial updates, and preference-change policy.
- Feature 8 owns recipe-aware filtering, nutrition eligibility, candidate
  evidence, and any verified relaxation evidence.
- Features 4/5 own ingredient/dish search paths and pass Feature 8 evidence
  through unchanged; Feature 6 displays upstream evidence without inference.
- Persist preferences only with their conversation; a new conversation starts
  without preferences.
- Diet and maximum calories are strict filters. A nutrition goal is a soft
  ranking signal after search relevance/ingredient fit.
- Never relax a strict filter or invoke web fallback solely because preferences
  produce no match.
- Do not infer diet/nutrition status from recipe names, ingredient text, or
  untrusted web content.
- Preserve Feature 1's authorization, idempotency, rate-limit, retention, and
  deletion boundaries. Coalesce rapid superseding edits where practical.
- No allergy/health-condition, cooking-time, serving-count, vegan, or
  pescatarian filters are added in this version.
- Use Docker from the first implementation slice and write failure tests before
  success tests. Do not use production credentials or data in tests.
- No implementation, commits, or pushes are authorized by this plan.

## Decision gates

| Gate | Needed before | Required outcome |
|---|---|---|
| **Gate 0 — Shared runtime** | All slices | Closed: reuse Feature 1's approved runtime and Docker foundation (F3-D22). |
| **Gate 1 — Preference state** | Slice 2 | Freeze the Feature 1/3 conversation persistence, atomic revision, update/clear, export/deletion, and retry contract (F3-D18/F3-D21). |
| **Gate 2 — Recipe evidence** | Slices 3–4 | Feature 8 defines verified diet evidence and separates calculation provenance from quality eligibility; F3-D23 is closed (estimates never satisfy strict calorie limits); F3-D17 remains open. |
| **Gate 3 — Search/result integration** | Slices 3–4 | Freeze the typed preference/evidence contract through Features 1/3/4/5/6/8 and Feature 6's display of unknown/estimated evidence (F3-D18/F3-D20). |
| **Gate 4 — Dish fallback** | Slice 4 | Closed at the policy level: preference-only no-match does not invoke web search (F3-D11/F3-D19); Feature 8's documents must reflect this. |
| **Gate 5 — Request limits** | Search/rerun release | Inherit approved Feature 1/5/8 request and provider budgets; approve coalescing/idempotency and operational limits (F3-D24). |

## Slice order, dependencies, and risk

| # | Slice | Visible result | Depends on | Risk |
|---|---|---|---|---|
| 1 | [Verify shared runtime](01-slice-docker-walking-skeleton.md) | Feature 3 reuses the shared app and test profile without adding runtime services. | Closed Gate 0 | Low: no duplicate foundation. |
| 2 | [Preference capture and conversation state](02-slice-preference-capture-and-conversation-state.md) | User saves, reopens, changes, or clears preferences in one conversation. | Slice 1; Gate 1. | High: conversation privacy, revision races, and persistence. |
| 3 | [Preferences in ingredient search](03-slice-preferences-on-ingredient-search.md) | Ingredient results obey strict preferences and apply the soft goal without changing ingredient-fit priority. | Slice 2; Gates 2–3. | High: quality eligibility and cross-feature evidence. |
| 4 | [Preferences in dish search and fallback](04-slice-preferences-on-dish-search-and-fallback.md) | Dish results apply the same preferences; only a genuine local dish miss may use the approved fallback. | Slice 2; Gates 2–4. | High: fallback consistency and web candidate status. |
| 5 | [User-approved filter relaxation](05-slice-user-approved-filter-relaxation.md) | User chooses a strict filter change, confirms any suggested calorie value, and sees results for the saved revision. | Slices 2–4; Gates 1–5. | Highest: stale evidence, concurrent updates, and misleading result state. |

## Parallelism

**No slices are currently approved for parallel implementation.** Slices 1–2
establish shared state and contracts. Slices 3 and 4 are possible parallel
candidates only after Gates 2–4 freeze the common Feature 8 evidence contract
and owners confirm disjoint files and no shared database/provider state. Until
then, run them serially. Slice 5 depends on both search paths and is serial.

## Verification contract

- For every slice, write failure tests first, run them to confirm the expected
  failure, implement the smallest behavior, rerun focused tests, then run the
  full Docker suite.
- Reuse the verified shared commands from Feature 1: `make test` and the
  focused Docker Compose pytest invocation recorded in Gate 0.
- Use an isolated disposable test database and fakes for identity, catalogue,
  search, and web boundaries. Never use live providers or production data in
  routine tests.
- Test unauthorized conversation access, invalid/stale updates, ambiguous
  persistence outcomes, stale search generations, unknown data, no-match
  handling, and provider/database failure as distinct from zero results.
- Verify that old results become visibly stale when preferences save but the
  subsequent search fails.
- Run the end-to-end browser journey after Slice 5 and save evidence under
  `5-results/`.
- Reuse Feature 1/4/5/6/8 boundaries; do not create a second app, database,
  preference service, result view, cache, or ranking implementation.

## Review focus

1. A foreign conversation, stale preference revision, or stale relaxation
   proposal cannot read or overwrite another/current state.
2. No calculated/estimated or unknown value satisfies a strict calorie filter;
   estimated values may only be displayed with provenance.
3. Preference-only no-match does not trigger web fallback; genuine dish-name
   miss, provider failure, and no reliable web recipe remain distinct outcomes.
4. A search failure after a preference save cannot leave old results appearing
   current for the new revision.
5. Rapid edits and repeated user actions cannot bypass Feature 1/5/8 request
   limits or duplicate external work.

## Approval gate

Review this roadmap and all five numbered slice documents. The design and plan
must be explicitly approved, and each gate must be closed before its dependent
slice begins. This plan does not authorize implementation.

## Open items at this planning checkpoint

- Resolve F3-D17: verified diet evidence.
- Freeze the exact F3-D18 contract fields and resolve F3-D20 Feature 6
  presentation.
- Align Feature 8's fallback and strict-calorie documents with resolved
  F3-D19/F3-D23 before implementation.
- Resolve F3-D21/F3-D24: data lifecycle and demo request/provider-cost limits.
  F3-D22/Gate 0 runtime is closed.
- Obtain owner approval of the design and this plan before implementation.

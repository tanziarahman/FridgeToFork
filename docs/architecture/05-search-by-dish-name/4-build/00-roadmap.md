# Feature 5 — Search by Dish Name: Build Roadmap

> **Plan only.** Follow the FridgeToFork OpenCode instructions and Build
> Playbook. Do not write application code or tests until the owner approves the
> Feature 5 design and this plan and closes the gates required for a slice. Run
> future checks in Docker. Do not commit or push.

**Goal:** Let a signed-in user search for a named dish locally first, use
validated web fallback only when no local candidate is plausible, and receive
source-tagged results or catalogue-backed suggestions.

**Architecture:** Feature 1 owns UI/authentication/application and web-tool
orchestration. Feature 8 owns local catalogue queries, web-recipe validation,
and permitted persistence. Feature 6 owns result presentation. Feature 5
introduces no separate agent, service, database, worker, or provider integration.

**Tech stack:** Reuse the approved Feature 1 Gate 0 runtime: Python 3.12,
FastAPI/Uvicorn, PostgreSQL 16, pytest, and the shared Docker services. The UI
framework and web provider remain open.

**Spec:** [Feature 5 design](../2-design/README.md), especially the
[system architecture](../2-design/02-system-architecture.md),
[domain model](../2-design/03-domain-model.md),
[boundary workflows](../2-design/04-workflows.md),
[guardrails](../2-design/05-guardrails-and-security.md),
[testing strategy](../2-design/07-testing-strategy.md), and
[owner decisions](../3-decisions/02-owner-decisions.md).

**Plan status:** Draft for owner review. The design is not approved for
implementation. Provider, cache, match-threshold, and reliability decisions
remain open; Gate 0 runtime is closed.

## Shared file-path contract

Paths under `src/` and `tests/` are logical file boundaries only. Gate 0
approves the Python runtime and Docker test commands; feature module paths and
the UI framework remain to be agreed. Do not duplicate root runtime files.

The root Docker files belong to the shared Feature 1 foundation and are
already present. Reuse the shared app/database/test profile; do not recreate
or modify it as part of Feature 5.

## Global constraints

- Feature 1 owns authentication, conversation context, application/web-tool
  orchestration, and the shared Docker/app/database runtime.
- Feature 8 owns local catalogue search, match-status evaluation, web-recipe
  validation, and permitted cache persistence.
- Feature 6 owns candidate presentation and selection.
- Search the local catalogue before cache/provider fallback. A cache hit must
  avoid a provider call.
- Web fallback requires no plausible local candidate, a cache miss, and
  provider-budget admission.
- Validate source URL, required fields, bounded sizes, source terms, and
  extraction quality before display or persistence.
- Cache only with documented source permission and the stricter cache-quality
  gate. Transient display also requires source terms to allow it.
- Provider-wide quotas/concurrency/spend caps apply across app instances,
  accounts, concurrent requests, and retries.
- Distinguish no web results, provider failure, pending/unknown completion,
  cache status unknown, and no reliable recipe.
- Similar-dish suggestions must be actual local catalogue records.
- No application code, tests, Docker configuration, dependencies, commits, or
  pushes are authorized by this plan.

## Decision gates

| Gate | Needed before | Required outcome |
|---|---|---|
| **Gate 0 — Shared runtime** | All slices | Closed: reuse Feature 1's approved runtime, Docker foundation, test runner, and commands. |
| **Gate 1 — Local match contract** | Slice 2 | Feature 8 evaluates local matching; owner approves the plausible-match threshold (F5-D01). |
| **Gate 2 — Provider and rights** | Slice 3 | Select provider and settle quotas, terms, retention, display/cache permission, extraction bounds, and cache key/freshness (F5-D02–D04). |
| **Gate 3 — Integration contract** | Slices 2–4 | Feature 1/8/6 agree on request, local-status, web-outcome, cache-status, and result contracts (F5-D05/F5-D07). |
| **Gate 4 — Cost and reliability** | Provider-backed release | Approve provider-wide budgets, idempotency/status reconciliation, cache-write reconciliation, usage accounting, and end-to-end deadline (F5-D06/F5-D11–D13). |
| **Gate 5 — Cross-feature policies** | Integration | Resolve conversation persistence (F2-D02) and preference integration with Feature 3 (F5-D08/F5-D09). |

## Slice order, dependencies, and risk

| # | Slice | Visible result | Depends on | Risk |
|---|---|---|---|---|
| 1 | [Reuse shared Docker foundation](01-slice-docker-walking-skeleton.md) | Feature 5 reuses the shared app/database/test profile; no runtime services are added. | Closed Gate 0 | Complete: shared foundation already implemented and verified |
| 2 | [Local dish lookup](02-slice-local-dish-lookup.md) | A dish name returns local candidates or a distinct no-plausible-local-match state. | Slice 1, Gates 1 and 3 | Medium: fuzzy-match quality |
| 3 | [Cache-first web fallback](03-slice-cache-first-web-fallback.md) | A local miss checks permitted cache, then invokes bounded web fallback and validates extraction. | Slice 2, Gates 2–4 | High: provider cost, rights, untrusted extraction |
| 4 | [No-usable-result recovery](04-slice-no-usable-result-recovery.md) | Web no-results/failures lead to catalogue-backed suggestions or a clear no-reliable-result state. | Slices 2–3, Gates 3–5 | Medium-high: consistent status and retry behavior |

## Parallelism

**No slices are marked safe to run in parallel.** Slice 2 establishes the
local match result consumed by Slice 3. Slice 3 establishes web/cache outcomes
consumed by Slice 4. All slices reuse shared Feature 1/8/6 state and contracts.

## Verification contract

- Each slice writes the listed failure tests first, runs them to confirm the
  expected failure, implements the minimum behavior, reruns focused tests, then
  runs the full Docker suite.
- Reuse the shared Docker test service and focused/full commands recorded in
  Feature 1 Gate 0.
- Use a disposable test database and fake identity, catalogue, cache, and web
  providers. Never use production credentials or live provider calls in routine
  tests.
- Keep provider failure, zero results, invalid extraction, cache status unknown,
  and no reliable recipe as distinct outcomes.
- Run planned browser journeys after Slice 4 and save evidence under
  `5-results/`.
- Reuse existing Feature 1/8/6 boundaries; do not create a second app, database,
  search service, or cache implementation.

## Review focus

1. Empty/oversized dish input and invalid session must be rejected before
   dispatch (Slices 1–2).
2. Weak local candidates must not incorrectly block web fallback (Slice 2).
3. Cache hits must avoid provider calls and cache misses must pass shared
   provider budget admission (Slice 3).
4. Malformed, unsafe, oversized, or unpermitted web content must not be shown
   or cached (Slice 3).
5. Provider no-results, provider failure, timeout/unknown completion, and
   cache-write ambiguity must not be reported as a successful no-match (Slices
   3–4).

## Approval gate

Review this roadmap and all four numbered slice documents. The design and plan
must be explicitly approved, and the gates required for a slice must be closed,
before implementation. This roadmap is not implementation approval.

## Open items at this planning checkpoint

- Resolve local-match threshold, provider/terms, display/cache permission,
  extraction quality, cache key/freshness, provider-wide caps, usage accounting,
  and timeout/cache-write reconciliation.
- Agree Feature 1/8/6 contracts, Feature 2 conversation persistence, Feature 3
  preference integration, and Feature 6 presentation behavior.
- Reuse the shared runtime; approve the open UI/provider choices that affect
  Feature 5.
- Implementation remains blocked until design and plan approval.

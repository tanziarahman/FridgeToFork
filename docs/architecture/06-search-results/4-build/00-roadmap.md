# Feature 6 — Search Results: Build Roadmap

> **Plan only.** Follow the FridgeToFork OpenCode instructions and Build
> Playbook. Do not write application code or tests until the owner approves the
> Feature 6 design and this plan and closes the gates required for a slice. Run
> future checks in Docker. Do not commit or push.

**Goal:** Present reliable, ranked local/web recipe candidates with clear
source, ingredient-match, and nutrition status, then let the user select one for
recipe details.

**Architecture:** Feature 6 is a presentation/state boundary inside the
existing Feature 1 application. It consumes ranked candidates from Features 4
and 5, preserves their order, and hands selection to Feature 7. It adds no
search ranking, database, service, worker, or cache.

**Tech stack:** Not selected. Reuse Feature 1's approved stack and Docker
runtime; do not assume languages, frameworks, images, ports, or commands.

**Spec:** [Feature 6 discovery](../1-discovery/01-discovery-notes.md),
[owner decisions](../3-decisions/01-owner-decisions.md), and the upstream
[Feature 4 discovery](../../04-search-by-ingredients/1-discovery/01-discovery-notes.md)
and [Feature 5 design](../../05-search-by-dish-name/2-design/README.md).

**Plan status:** Draft for owner review. Feature 6 design documents have not
yet been written or approved. Layout, pagination, card fields, preference
indicators, and Feature 7 detail handoff remain open.

## Shared file-path contract

Paths under `src/` and `tests/` are logical file boundaries only. Gate 0 freezes
exact filenames, extensions, framework conventions, and test commands after
the stack is selected. Do not invent stack-specific paths to fill these gaps.

Feature 1 owns the application/UI deployment, Feature 4/5 own candidate
matching/ranking, and Feature 7 owns recipe details. Feature 6 adds no
independent service or data store.

## Docker runtime scope

Feature 6 reuses the project runtime; it adds no container:

| Runtime | Role in Feature 6 | Change |
|---|---|---|
| `app` — shared application container | Hosts Feature 1 orchestration and Feature 6 result UI/state | Extend existing app; no new service |
| `db` — shared application database | Stores existing conversation/catalog/cache data owned by Features 1/8 | Reuse existing service; Feature 6 adds no result database |
| `test` — test profile/container | Runs focused and full Feature 6 tests | Reuse existing test image/profile and disposable database |
| User browser — not a container | Displays result sections/cards and handles view state | No Docker service |
| Identity provider — external | Authentication handled by Feature 1 | No Feature 6 service |

Ports, images, environment variables, and volumes follow Feature 1's Gate 0
runtime contract; do not invent Feature 6-specific values.

## Global constraints

- Feature 1 owns authentication, conversation context, orchestration, and the
  shared Docker/app/database runtime.
- Features 4 and 5 own candidate matching/ranking and return source/quality
  metadata. Feature 6 preserves their order and does not recalculate matches.
- Feature 6 displays at most three reliable initial results provisionally;
  F6-D05 must settle whether this is a combined or per-source limit.
- Keep uncertain/near-miss/similar candidates in **Other possibilities**, outside
  the reliable top-three count, as resolved in F6-D10.
- Use explicit reliability/display classifications from Features 4/5 as
  resolved in F6-D12; do not infer them in Feature 6.
- Do not fill missing slots with weak matches.
- Keep local and web candidates clearly separated; web candidates carry
  **From the web** and tool-supplied source attribution.
- Calories are displayed as estimated when estimated and unavailable when
  missing; never turn unknown into zero or a precise claim.
- Feature 3 owns preference capture. Feature 6 displays preference-match status
  only when returned by the owning search/data contract; it must not infer it.
- Feature 7 owns recipe details. Selection passes the stable candidate/source
  reference; Feature 6 does not become the source of recipe data.
- No new containers, database tables, ranking logic, provider calls, or
  application code/tests are authorized by this plan.

## Decision gates

| Gate | Needed before | Required outcome |
|---|---|---|
| **Gate 0 — Shared runtime** | Slice 1 | Reuse Feature 1's Docker/app/database foundation; select the test runner and exact paths/commands. |
| **Gate 1 — Candidate contract** | Slice 2 | Features 4/5 agree on candidate ID, ranking, source, reliability class, nutrition status, page continuation, and pending-operation status fields. |
| **Gate 2 — Presentation decisions** | Slices 2–3 | Answer F6-D04–F6-D08: layout, initial cap, See-more behavior, card fields, and preference indicators; apply resolved F6-D10/F6-D12 rules for Other possibilities. |
| **Gate 3 — Detail handoff** | Slice 4 | Feature 7 agrees on opaque selection handle, source/snapshot resolution, and stale-selection behavior (F6-D09/F6-D11). |
| **Gate 4 — Project stack** | Any implementation | Select/reuse the project-wide stack, Docker images, ports, environment, and test commands. |

## Slice order, dependencies, and risk

| # | Slice | Visible result | Depends on | Risk |
|---|---|---|---|---|
| 1 | [Shared Docker walking skeleton](01-slice-docker-walking-skeleton.md) | Shared app starts in Docker and one health/smoke test passes. | Gate 0; shared Feature 1 foundation | Medium: establishes shared runtime |
| 2 | [Initial grouped results](02-slice-initial-grouped-results.md) | User sees up to three reliable candidates, source-grouped and ranked. | Slice 1, Gate 1–2 | Medium: contract/data-status fidelity |
| 3 | [See more results](03-slice-see-more-results.md) | One query-level next page appends candidates, then groups them by source without duplicates or reordering. | Slice 2, Gate 2 | Medium: paging and UI state |
| 4 | [Select and open recipe details](04-slice-select-and-open-details.md) | Selecting a result opens the matching Feature 7 detail record. | Slices 1–3, Gate 3 | Medium-high: stable identity/source handoff |

## Parallelism

**No slices are marked safe to run in parallel.** Slice 3 shares result-list
state and paging with Slice 2; Slice 4 consumes the candidate identities
produced by both. Slice 1 establishes the shared runtime.

## Verification contract

- For each slice: write failure tests first, run them to confirm the expected
  failure, implement the smallest behavior, rerun focused tests, then run the
  full Docker suite.
- Use an isolated test database and fake Feature 4/5/7 contracts. Do not use
  production data or provider credentials.
- Keep focused/full test commands Docker-only and establish their exact form in
  Slice 1 after the test runner is selected.
- Slice 1 establishes the actual Docker test service and commands; until Gate 0,
  no application command is assumed.
- Keep unavailable/estimated nutrition, web source, partial match, stale
  candidate, and no-results states distinct.
- Run planned browser journeys after Slice 4 and save evidence under
  `5-results/`.
- Reuse Feature 1/4/5/7 boundaries. Do not add a Feature 6 backend, search
  algorithm, database, cache, or worker.

## Review focus

1. A missing/invalid candidate field must not render a misleading card
   (Slice 2).
2. Unknown calories must not appear as zero or an exact value (Slice 2).
3. Web results must not lose their source tag or be confused with local results
   (Slices 2–3).
4. See-more failures/duplicates must not erase or duplicate already visible
   candidates (Slice 3).
5. Stale/foreign candidate selection must not open another recipe or account's
   data (Slice 4).

## Approval gate

Review this roadmap and all four numbered slice documents. The design and plan
must be explicitly approved, and required gates closed, before implementation.
This roadmap is not implementation approval.

## Open items at this planning checkpoint

- Write and review Feature 6 design documents; approve the provisional
  one-page source-section layout before implementation.
- Answer F6-D04–F6-D09, especially initial result count, See-more paging, card
  fields, and Feature 7 handoff.
- Confirm Feature 4/5 candidate contracts and Feature 7 detail contract.
- Resolve project stack/runtime and Feature 1 walking-skeleton status.

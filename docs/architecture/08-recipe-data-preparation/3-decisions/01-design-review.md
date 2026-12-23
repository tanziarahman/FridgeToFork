# Feature 8 — Independent Design Review

**Review date:** 2026-12-08  
**Scope:** Draft documents in `2-design/` before the fixes recorded below.  
**Reviewers:** `security-reviewer` (security), `architect` (reliability),
`general` (cost), and `code-architect` (simplicity), each working
independently and read-only.

## Summary

- **No CRITICAL findings.**
- The design remains **Option B: a reviewed snapshot plus background
  enrichment**, as selected by the owner.
- The design documents were revised against the findings below. The
  dispositions describe design constraints and required tests; they are not
  evidence that any implementation exists or passes.
- External provider selection, data-rights verification, calibrated thresholds,
  numeric budgets, and provider cost limits remain open in
  `2-design/09-open-decisions.md`.
- **Status:** Revised draft for owner review. Do not implement until the owner
  approves the complete design and closes the required gates.

## Security reviewer

1. **HIGH — Web extraction lacked SSRF controls.**  
   **Evidence:** Original `02-system-architecture.md` query flow and
   `04-workflows.md` web fallback.  
   **Disposition: Addressed in the design.** `06-guardrails-and-reliability.md`
   now requires HTTPS/public-address restrictions, redirect and DNS
   revalidation, allowed-port limits, response-size/time limits, and outbound
   network controls where available. `07-testing-and-roadmap.md` adds private
   address, redirect, size, and timeout tests. Implementation must test these
   controls; the design does not claim they already exist.

2. **HIGH — Prompt-injection handling was stated as a rule but lacked a
   boundary.**  
   **Evidence:** `02-system-architecture.md` integration boundary and
   `06-guardrails-and-reliability.md` external-data rules.  
   **Disposition: Addressed in the design.** Retrieved recipe text is bounded
   inert data, separated from trusted instructions; it cannot select tools or
   change ranking. Model output must be validated against application-provided
   candidate IDs/fields. Adversarial-content tests are added to
   `07-testing-and-roadmap.md`.

3. **HIGH — USDA mappings lacked an operational approval state.**  
   **Evidence:** `03-domain-model.md` ingredient-nutrition records and the
   owner-approved hard-match gate.  
   **Disposition: Addressed at the design-contract level; detailed review UI
   remains open.** Mapping status/basis/reviewer provenance are modeled.
   Similarity score alone never approves a mapping. New matches start
   `pending_review`; only reviewed mappings or previously approved aliases can
   qualify for hard nutrition matches. The local review interface is recorded
   as an open implementation decision.

4. **MEDIUM — Web-cache permission and expiry were not enforceable.**  
   **Evidence:** `03-domain-model.md` web-recipe cache and
   `04-workflows.md` fallback.  
   **Disposition: Addressed in the design.** `06-guardrails-and-reliability.md`
   defaults to no persistent web-recipe content caching without recorded
   source-specific permission; any allowed cache records its basis, review
   date, expiry, and deletion/revalidation rule. Exact provider/source terms
   remain open.

5. **MEDIUM — Provider data minimization and retention were underspecified.**  
   **Evidence:** `02-system-architecture.md` external-provider boundaries and
   `09-open-decisions.md` provider choices.  
   **Disposition: Partially addressed; provider-specific sign-off deferred.**
   `06-guardrails-and-reliability.md` now limits web, USDA, classifier, and LLM
   inputs to the fields each needs and excludes account IDs/unrelated chat
   history. Provider retention/training terms must be recorded before enabling
   each integration; exact terms depend on provider selection.

## Reliability reviewer

1. **HIGH — Snapshot activation/rollback lacked a read-boundary rule.**  
   **Evidence:** `02-system-architecture.md` data-preparation flow and
   `03-domain-model.md` snapshot model.  
   **Disposition: Addressed in the design.** `ACTIVE_SNAPSHOT_POINTER` is the
   single active-version reference. Promotion/rollback is an atomic pointer
   change; every request pins one snapshot version, and only overlays for that
   version may be applied.

2. **HIGH — Lease expiry did not fence stale workers.**  
   **Evidence:** `03-domain-model.md` enrichment job and
   `04-workflows.md` enrichment flow.  
   **Disposition: Addressed in the design.** Jobs carry lease owner, expiry,
   and monotonically increasing lease generation. Completion and overlay
   writes are accepted only from the current generation.

3. **HIGH — Import recovery lacked a completeness boundary.**  
   **Evidence:** `02-system-architecture.md` snapshot import and
   `03-domain-model.md` import-run model.  
   **Disposition: Addressed in the design.** `ImportRun` records input/output
   hashes, source lineage, transform version, expected/accepted/rejected
   counts, report path, and lifecycle state. Promotion requires a completed
   run with matching counts, lineage, and validation report; partial staging
   data cannot be promoted.

4. **HIGH — Cache/export lineage did not prevent mixed stale artifacts.**  
   **Evidence:** Discovery’s output/cache mismatch and
   `07-testing-and-roadmap.md` data-contract tests.  
   **Disposition: Addressed in the design.** The import manifest binds source,
   cache/mapping exports, and derived outputs by hashes and verifies
   `Srno` coverage. Mixed/stale bundles are rejected; the known initial
   mismatch must be reconciled or regenerated before promotion.

5. **MEDIUM — USDA rate limiting could be process-local.**  
   **Evidence:** `06-guardrails-and-reliability.md` rate-limiting strategy and
   the prep/worker container plan.  
   **Disposition: Addressed in the design; provider quota details remain
   open.** Prep and workers use one DB-backed quota coordinator, keyed to the
   actual provider quota scope. Start with one active USDA caller; verify
   current quota terms before scaling.

6. **MEDIUM — Backup/restore contract was deferred.**  
   **Evidence:** `06-guardrails-and-reliability.md` backups and
   `09-open-decisions.md` retention.  
   **Disposition: Out of scope for this non-production demo.** No app-managed
   backup/restore service or restore drill is planned. Active-data deletion,
   third-party retention disclosures, and source-term cleanup remain required.

7. **MEDIUM — Readiness and operational alerts lacked actionable signals.**  
   **Evidence:** `06-guardrails-and-reliability.md` observability and
   `08-docker-runtime.md` health checks.  
   **Disposition: Addressed at the design level.** Separate app liveness from
   DB/catalog readiness; monitor oldest pending job, lease reclaim/retry
   exhaustion, import/promotion failures, provider errors/429s, and worker
   progress. Production SLOs are out of scope; demo request/cost limits remain.

8. **LOW — Test configuration could target the wrong database.**  
   **Evidence:** `08-docker-runtime.md` test service.  
   **Disposition: Addressed in the design.** Reuse the shared DB service but
   connect tests to a distinct disposable test database/schema. The test
   process must fail closed if its target is not explicitly test-only; no
   active recipe data is mounted into tests.

## Cost reviewer

1. **MEDIUM — No workload or cost envelope was agreed.**  
   **Evidence:** `09-open-decisions.md` capacity/cost items.  
   **Disposition: Deferred pending provider pricing and workload assumptions.**
   No dollar estimate is claimed. Provider selection, expected usage, and
   monthly/peak budget must be agreed before cost sign-off.

2. **MEDIUM — LLM use lacked per-request limits.**  
   **Evidence:** `02-system-architecture.md` LLM role and `09-open-decisions.md`
   provider/cost questions.  
   **Disposition: Addressed as a proposed cap; exact token budgets remain
   open.** Default to one bounded LLM call per user turn, with bounded current
   thread context/output; finalize numerical ceilings with the selected model.

3. **MEDIUM — One-time classification volume and batching were undefined.**  
   **Evidence:** `09-open-decisions.md` classifier method and the 6,865-recipe
   discovery data.  
   **Disposition: Addressed as a proposed workflow.** Classification runs
   offline, once per recipe/version, with a dry-run count and budget before
   model calls. The classifier remains optional; provider, batch size, and
   one-time call budget are open.

4. **MEDIUM — Web fallback could incur repeated provider spend.**  
   **Evidence:** `04-workflows.md` web fallback and cache policy.  
   **Disposition: Addressed at the design level; numeric caps remain open.**
   Check permitted cache first, deduplicate URLs, cap searches/results/pages
   and retries per request, and cache only when source terms permit.

5. **MEDIUM — USDA API request volume can exceed one call per ingredient.**  
   **Evidence:** `recipe-data/usda_nutrition.py` lookup behavior and
   `06-guardrails-and-reliability.md` shared limiter.  
   **Disposition: Addressed at the design level; exact quota/cost is open.**
   Deduplicate by canonical ingredient/snapshot, coordinate all callers with a
   shared rate limiter, cache no-match/failure states with a recheck policy,
   and dry-run refresh call counts. The existing 3.8-second interval is not
   treated as a confirmed current provider quota.

6. **MEDIUM — Import/recalculation could accidentally make live USDA calls.**  
   **Evidence:** `04-workflows.md` data-prep flow and `08-docker-runtime.md`
   data-prep service.  
   **Disposition: Addressed in the design.** Ordinary import/recalculation is
   offline from approved local/cache inputs. A separate refresh mode previews
   expected calls and requires explicit operator confirmation.

7. **LOW — Snapshots, overlays, jobs, and web cache can accumulate.**
   **Evidence:** `06-guardrails-and-reliability.md` retention and
   `09-open-decisions.md`.  
   **Disposition: Demo cleanup remains open.** Cleanup is still required for
   superseded snapshots, terminal jobs, and permitted web-cache entries;
   production backup retention is out of scope.

8. **LOW — Worker/container cost cannot yet be sized.**  
   **Evidence:** `08-docker-runtime.md` worker role.  
   **Disposition: Addressed as the initial operating rule.** Start one worker,
   sleep when idle, and scale only against measured backlog and shared quota;
   hosting cost remains open until deployment selection.

## Simplicity reviewer

1. **HIGH — Enrichment jobs/overlays had ambiguous ingredient-or-recipe
   targets.**  
   **Evidence:** `03-domain-model.md` and `04-workflows.md`.  
   **Disposition: Addressed in the design.** Jobs are ingredient-scoped and
   keyed by canonical ingredient, base snapshot, and transform version.
   Approved ingredient overlays cause affected recipe aggregates to be
   recomputed into versioned recipe overlays.

2. **MEDIUM — Snapshot promotion lacked a single active-version rule.**  
   **Evidence:** `02-system-architecture.md` and `03-domain-model.md`.  
   **Disposition: Addressed.** One active pointer is swapped atomically;
   requests pin a version and only overlays tied to it are applied. A new
   snapshot does not inherit old overlays unless a reviewed prep run includes
   them.

3. **MEDIUM — Feature 8 risked duplicating Feature 1's app/UI/web boundaries.**  
   **Evidence:** `02-system-architecture.md` logical components.  
   **Disposition: Addressed.** Feature 1 owns UI, authentication, chat,
   prompt orchestration, and web-tool orchestration. Feature 8 supplies
   catalog/nutrition, prep, quality-gate, and enrichment modules inside the
   same modular monolith.

4. **LOW — Optional classifier looked like a committed provider component.**  
   **Evidence:** `02-system-architecture.md`, `08-docker-runtime.md`, and
   `09-open-decisions.md`.  
   **Disposition: Addressed.** Classification remains a one-time prep-stage
   capability; no provider/container is committed unless the owner selects a
   model-based approach.

**Docker note:** Feature 8 reuses Feature 1's app/database/test profile. It
adds one-shot `data-prep` and same-image `nutrition-worker` processes; it does
not add a second database, queue, or cache service.

## Remaining approval gates

- UI framework and external provider selection/terms/pricing; the shared
  runtime is approved.
- Exact per-provider cost limits and demo request caps. Production workload
  targets are out of scope.
- Calibrated ingredient-mapping approval/alias rules and plausible quantity
  bounds; the strict hard-match baseline itself is owner-approved.
- Reconciliation of the current cache/export mismatch and disposition of
  known high-impact data outliers before the first snapshot promotion.
- Source-dataset redistribution terms and web-cache permission/retention.
- Exact UI/CLI for mapping review, snapshot promotion, and background-job
  status; proposed local flow is documented.
- Demo data cleanup periods and any provider/source retention disclosures.

No application code, tests, Docker files, API requests, or data modifications
were made as part of this review.

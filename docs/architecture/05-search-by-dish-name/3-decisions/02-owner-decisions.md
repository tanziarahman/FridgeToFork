# Feature 5 Owner Decisions

## Status and instructions

**Status:** Owner answers pending. Each question has a recommendation; record
the owner's answer and reason before treating it as settled. Recommendations
are proposals, not decisions.

## Local matching

### F5-D01 — Plausible local-match threshold

**Question:** What local fuzzy-match threshold makes a candidate plausible
enough to avoid web fallback?

**Recommended answer:** Calibrate against representative dish-name queries.
Review false positives and false negatives with Feature 8; do not use a raw
score alone as the decision.

**Reason:** The threshold determines when potentially billable web fallback
occurs and must be measured against the actual catalogue.

**Owner answer:** Pending.

**Owner reason:** Pending.

## Web provider, extraction, and cache

### F5-D02 — Web provider

**Question:** Which web-search and recipe-extraction provider is acceptable,
including its terms, quotas, retention, and data-processing requirements?

**Recommended answer:** Reuse Feature 1's web-tools boundary and select a
provider only after reviewing cost, terms, privacy/retention, and reliability.

**Reason:** Feature 1 owns web orchestration; Feature 5 should not introduce a
parallel provider integration.

**Owner answer:** Pending.

**Owner reason:** Pending.

### F5-D03 — Extraction quality and limits

**Question:** What bounds and quality checks are required beyond source URL,
ingredients, quantities, and instructions?

**Recommended answer:** Approve per-field, ingredient-count, and aggregate-size
limits. Reject incomplete, unsafe, or malformed content. Require a display
quality gate for transient results and a stricter quality gate for caching.

**Reason:** A page can contain all expected fields yet still be inaccurate,
oversized, or unsafe to render or retain.

**Owner answer:** Pending.

**Owner reason:** Pending.

### F5-D04 — Display/cache permission and lifecycle

**Question:** What evidence proves permission for transient display versus
persistent reuse, and what stable cache key/freshness, expiry, refresh,
attribution, deletion, and concurrent-miss rules apply?

**Recommended answer:** Check for a fresh, permission-approved cache entry
before web calls. Cache only with documented source-specific permission and a
passed cache-quality gate. Record permission basis, source URL, fetch time,
transform/parser version, and expiry; coalesce concurrent identical misses.
Display transiently only when source terms permit display.

**Reason:** Cache-first lookup reduces repeated provider spend; separate
display/cache permissions and quality gates control reuse risk.

**Owner answer:** Pending.

**Owner reason:** Pending.

## Integration and operations

### F5-D05 — Typed integration contract

**Question:** What request, status, candidate, and error types pass among
Feature 1, Feature 8, and Feature 6?

**Recommended answer:** Use one typed in-process contract with local/web source
tags, explicit plausible/weak/no-local-match status, bounded errors, and a
distinct no-reliable-result state. Feature 8 reports match status; Feature 1
decides whether to invoke web search.

**Reason:** This preserves module ownership and avoids a competing Feature 5
orchestration boundary.

**Owner answer:** Pending.

**Owner reason:** Pending.

### F5-D06 — Provider budgets and usage accounting

**Question:** What request/page caps, per-account and provider-wide quotas,
concurrency limits, total spend caps, usage metrics, and alerts apply across
all app instances?

**Recommended answer:** Set hard per-request caps, coordinated provider-wide
quota/concurrency limits, and an aggregate spend ceiling before enabling web
fallback. Record redacted provider, operation, billed units, pricing version,
and outcome. Define alert and stop/degrade thresholds.

**Reason:** Per-account limits alone cannot prevent concurrent accounts or app
instances from exceeding shared quotas and budgets.

**Owner answer:** Pending.

**Owner reason:** Pending.

### F5-D07 — Result presentation

**Question:** What source/near-miss labels and attribution does Feature 6 show?

**Recommended answer:** Preserve **From the web**, the source URL, local/web
distinction, near-miss state, and no-reliable-result state in the Feature 6
contract.

**Reason:** Users need to distinguish curated recipes, web recipes, and
non-matches.

**Owner answer:** Pending with Feature 6.

**Owner reason:** Pending.

### F5-D08 — Conversation persistence

**Question:** How is the submitted dish-name request recorded in the
account-owned conversation?

**Recommended answer:** Inherit Feature 1/Feature 2's conversation and
idempotency policy; create no Feature 5 history store.

**Reason:** Conversation ownership, export, deletion, and retention already
belong to Feature 1. The pending Feature 2 decision F2-D02 is the governing
dependency.

**Owner answer:** Pending through Feature 1/Feature 2 decision F2-D02.

**Owner reason:** Pending.

### F5-D09 — Preference integration

**Question:** When should Feature 3's filters be passed to local and web search,
and which constraints can be verified for web candidates?

**Recommended answer:** Keep the baseline Feature 5 request dish-name-only.
Integrate filters only through Feature 3's approved contract, and do not claim a
web candidate meets a constraint it cannot verify.

**Reason:** This keeps Feature 5's initial scope focused and avoids unsupported
filter claims.

**Owner answer:** Feature 8 applies preferences to local recipe data and returns
per-candidate evidence; Feature 5 passes that evidence through unchanged. Web
fallback is allowed only when no plausible local dish candidate exists, not
because a local candidate fails a strict preference. Web candidates with
unknown/estimated evidence do not satisfy strict filters.

**Owner reason:** F3-D11, F3-D18, and F3-D23 define the behavior and evidence
ownership.

**Date:** 2026-12-23.

### F5-D10 — Shared runtime and Docker

**Question:** Which approved runtime, database, test runner, images, ports, and
Docker commands should this feature reuse?

**Recommended answer:** Inherit the project/Feature 1 stack and runtime; add no
Feature 5-specific containers.

**Reason:** The modular-monolith direction and shared runtime are already
approved at the architecture level.

**Owner answer:** Reuse the approved Feature 1 Gate 0 runtime: Python 3.12,
FastAPI/Uvicorn, PostgreSQL 16, pytest, and the shared Docker services. The UI
framework and Feature 5 web provider remain open.

**Owner reason:** Gate 0 is approved; Feature 5 must not introduce a separate
stack or runtime.

**Date:** 2026-12-23.

### F5-D11 — Ambiguous provider completion

**Question:** What happens when a web provider may have completed a request but
Feature 1 timed out before receiving the response? Does the selected provider
support idempotency or operation-status reconciliation?

**Recommended answer:** Use Feature 1's durable operation status and pass a
provider idempotency key where supported. If completion remains ambiguous,
keep the outcome pending/unknown; do not blindly repeat billable work.

**Reason:** Application request idempotency does not guarantee that the
external provider supports idempotent calls.

**Owner answer:** Pending with Feature 1 and provider selection.

**Owner reason:** Pending.

### F5-D12 — Cache-write reconciliation

**Question:** What key makes a web-recipe cache write idempotent, and how is an
unknown commit reconciled?

**Recommended answer:** Use a stable Feature 8 cache-write key and read-after-
timeout reconciliation before retrying or claiming stored/transient status.

**Reason:** A database timeout can occur after commit; the application must not
misreport a cached recipe or create duplicates.

**Owner answer:** Pending with Feature 8.

**Owner reason:** Pending.

### F5-D13 — End-to-end request deadline

**Question:** What total time budget applies across local lookup, cache check,
provider search/extraction, validation, persistence, and fallback?

**Recommended answer:** Set one overall deadline with a budget per stage and
reserve time for local recovery; return a typed timeout/pending result rather
than “no match” when exhausted.

**Reason:** Independent stage timeouts can add up to an unbounded user wait.

**Owner answer:** Pending in project service-target/provider decisions.

**Owner reason:** Pending.

## Open items at this planning checkpoint

- Owner answers remain pending for **F5-D01–F5-D06** and **F5-D11–F5-D13**;
  D07–D08 and D12–D13 remain dependencies on Features 6, 1/2, and 8.
- F5-D09 preference ownership/fallback behavior and F5-D10 shared runtime are
  resolved; the web provider and its terms remain open.
- Feature 8's fuzzy threshold, provider selection, cache rules, and budget
  decisions remain dependencies.
- Feature 1/8/6 typed contracts and
  conversation persistence remain open.
- Feature 5 design approval and provider decisions are still required
  before implementation.

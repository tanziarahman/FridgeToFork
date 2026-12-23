# Feature 2 Owner Decisions

## Status and instructions

**Status:** One inherited decision is recorded; remaining owner answers are
pending. Recommendations are not decisions. For each pending item, the owner
should provide an answer and reason before treating it as settled.

The design is stack-neutral and remains unapproved for implementation.

## Product and access

### F2-D01 — Sign-in requirement — Resolved by Feature 1 policy

**Question:** Can a user search as a guest, or must they sign in?

**Recommended answer:** Require sign-in for all recipe searches.

**Reason:** Feature 1's approved guardrails require accounts for all recipe
searches. Feature 2 inherits that policy and does not reopen it.

**Owner answer:** Sign-in is required for all recipe searches.

**Owner reason:** Recorded from the owner-approved policy in
`docs/architecture/01-accounts-and-access/2-design/05-guardrails-and-reliability.md`.

This is inherited, not reopened by Feature 2.

### F2-D02 — Persist submitted searches

**Question:** Should each submitted search be saved in the selected conversation,
including its path and cuisine choice? If so, when relative to search handoff?

**Recommended answer:** Yes. Feature 1's orchestrator should persist it as a
user turn in the active conversation, including structured path/cuisine
metadata and the idempotency key, before dispatch. If dispatch fails, keep the
user turn, report the failure, and let a retry with the same key continue
without duplicating the turn. Do not create a Feature 2 search table.

**Reason:** This reuses Feature 1's private chat-history model and keeps the
conversation understandable and exportable. Persist-before-dispatch gives
timeouts a durable request identity; Feature 1's ownership, export, deletion,
and retention rules apply, and the UI/privacy disclosure must be clear.

**Owner answer:** Pending.

**Owner reason:** Pending.

### F2-D03 — Start another search

**Question:** After a search is submitted, how does the user start another one?

**Recommended answer:** Provide a **New search** action that returns to the
two-path choice with blank path-specific input, while leaving prior submitted
turns in the conversation.

**Reason:** It makes the two paths reusable without confusing a new request
with the previous one.

**Owner answer:** Pending.

**Owner reason:** Pending.

### F2-D04 — User-facing labels

**Question:** What labels and helper text should the path choices and controls
use?

**Recommended answer:** Start with **I have ingredients** and **I want a
specific recipe**, followed by **Confirm**, **Back**, and **Search**. Add short
examples under each input; review wording and accessibility during UI design.

**Reason:** The labels describe the distinct intent without calling them
separate agents.

**Owner answer:** Pending.

**Owner reason:** Pending.

## Request contract and catalogue

### F2-D05 — Handoff contract

**Question:** What request and acknowledgement/error contract should Feature 2
use with Feature 8?

**Recommended answer:** Use a typed, in-process request with a path discriminator
and mutually exclusive path fields. For the first version, use a synchronous
call and return a terminal outcome; do not report “accepted” for work that is
neither completed nor durably queued. A retry with the same idempotency key
returns the known outcome or a clear in-progress state. Do not use an LLM to
infer the path.

**Reason:** This follows the selected Option A and Feature 1's modular-monolith
direction while keeping routing deterministic.

**Owner answer:** Pending.

**Owner reason:** Pending.

### F2-D06 — Cuisine options and cutoff

**Question:** Which cuisines should appear, and what minimum recipe count makes
a cuisine useful?

**Recommended answer:** Derive options from the active, validated catalogue.
Review its cuisine-count distribution first, then choose and document a
minimum-count cutoff; do not hardcode a guessed number before seeing the data.
Return the snapshot version with each option set and reject stale selections.

**Reason:** The threshold depends on the real catalogue and is already an open
Feature 1/Feature 8 product decision.

**Owner answer:** Pending; decide the numeric cutoff after reviewing the data.

**Owner reason:** Pending.

### F2-D07 — Input size limits

**Question:** What maximum recipe-name length, ingredient count, and total input
size should be accepted?

**Recommended answer:** Approve explicit recipe-name length, ingredient-count,
and aggregate-size ceilings before implementation; derive numeric values from
the Feature 8 request contract and runtime constraints, then reject excess
input with a clear correction message.

**Reason:** Server-side ceilings protect parsing, persistence, search, and later
provider-backed work without arbitrarily blocking realistic requests.

**Owner answer:** Pending.

**Owner reason:** Pending.

### F2-D08 — Retry and deduplication

**Question:** How should the application handle a timeout followed by a retry
when the first submission may have succeeded?

**Recommended answer:** Require a stable idempotency key scoped to the verified
account, conversation, and operation. Reuse it for retries and return or
reconcile the existing outcome instead of persisting or dispatching duplicate
work. Keep correlation IDs separate.

**Reason:** The UI cannot know whether a timed-out request reached the server.

**Owner answer:** Pending.

**Owner reason:** Pending.

### F2-D09 — Cuisine-list failure

**Question:** What should happen if the cuisine choices cannot be loaded?

**Recommended answer:** Keep the optional **Any** choice usable and allow an
unfiltered ingredient request if the search contract supports it; disable only
the unavailable filter and show a non-blocking message.

**Reason:** Cuisine is optional, so a filter-list failure should not prevent a
search that does not need the filter.

**Owner answer:** Pending.

**Owner reason:** Pending.

## Runtime and operations

### F2-D10 — Shared application runtime

**Question:** Which language/runtime, application framework, database engine,
and test runner will this feature reuse?

**Recommended answer:** Make one project-wide choice and have Feature 2 inherit
Feature 1's stack; do not choose a separate stack for this feature.

**Reason:** The application is planned as one modular monolith and the shared
runtime is a prerequisite.

**Owner answer:** Reuse the approved Feature 1 Gate 0 runtime: Python 3.12,
FastAPI/Uvicorn, PostgreSQL 16, pytest, and the shared Docker services. The
separate UI framework remains open.

**Owner reason:** Gate 0 was approved on 2026-12-15 and is the shared runtime
for this modular monolith.

**Date:** 2026-12-23.

### F2-D11 — Service targets

**Question:** What latency, availability, request-rate, and concurrent-user
targets should guide the design?

**Recommended answer:** Set the targets at the project level before production
readiness, using a measured local-catalog baseline and expected workload rather
than inventing an SLO in Feature 2.

**Reason:** The target depends on deployment scale and provider/runtime choices
that are not selected.

**Owner answer:** No production latency, availability, request-rate, or
concurrent-user SLO is required for this non-production demo. Demo request
limits and provider-cost controls remain covered by F2-D14/F2-D15.

**Owner reason:** Production readiness is out of scope; bounded demo/provider
usage remains necessary.

**Date:** 2026-12-23.

### F2-D12 — Docker runtime contract

**Question:** What images, ports, environment variables, health checks, and
Docker test commands apply?

**Recommended answer:** Inherit Feature 1's approved Docker contract. Feature 2
adds no container, port, or database; exact values are set when the shared stack
is selected.

**Reason:** A feature-specific runtime would duplicate the shared application
and database foundation.

**Owner answer:** Reuse Feature 1's approved Gate 0 runtime and Docker contract:
Python 3.12, FastAPI/Uvicorn, PostgreSQL 16, pytest, host port
`127.0.0.1:8000`, and the shared app/database/test profile.

**Owner reason:** Feature 2 adds no separate app, database, or runtime.

**Date:** 2026-12-23.

### F2-D13 — Draft behavior after reload

**Question:** Should an unsent form draft survive a page reload or browser
restart?

**Recommended answer:** Do not persist unsent recipe/ingredient drafts across a
reload. If a submitted request timed out, recover its status using the same
idempotency key rather than creating a new request.

**Reason:** This is simpler and avoids retaining potentially personal ingredient
lists in browser storage, while preserving safe retry semantics for submitted
requests.

**Owner answer:** Pending.

**Owner reason:** Pending.

### F2-D14 — Request and provider budgets

**Question:** What server-side rate/concurrency limits apply to all searches,
and what per-request provider caps apply before provider-backed search is
enabled?

**Recommended answer:** Require application-enforced per-account rate and
concurrency limits plus a global capacity guard before any search dispatch.
Before provider-backed paths are enabled, also require per-request
provider-call/time caps and a cost guard. Set numeric thresholds with the
owning feature after providers and workload are known.

**Reason:** UI duplicate prevention alone is bypassable, and provider-backed
fallback can have direct cost.

**Owner answer:** Pending.

**Owner reason:** Pending.

### F2-D15 — Usage measurement and alerts

**Question:** Which redacted usage counters and budget thresholds should be
monitored?

**Recommended answer:** Count accepted/rejected submissions, retries and
deduplications, plus downstream provider calls/usage by feature and path. Set
budget alerts at the provider-owning boundary; never log user-entered text for
cost attribution.

**Reason:** Request volume and spend need to be attributable without retaining
recipe or ingredient text in logs.

**Owner answer:** Pending.

**Owner reason:** Pending.

### F2-D16 — Clear cuisine on path switch

**Question:** When the user leaves the Ingredients path, should switching paths
clear its cuisine selection as well as its text?

**Recommended answer:** Yes. Clear the complete ingredient-path draft,
including cuisine, when switching away.

**Reason:** It prevents a hidden, stale cuisine filter from unexpectedly
reappearing if the user later returns to that path.

**Owner answer:** Pending.

**Owner reason:** Pending.

## Open items at this planning checkpoint

- Owner answers remain pending for **F2-D02–F2-D09 and F2-D13–F2-D16**.
  F2-D01 is resolved by Feature 1's sign-in policy; F2-D10/F2-D12 are resolved
  by Gate 0; F2-D11's production SLOs are out of scope.
- The cuisine cutoff awaits an active-catalogue count review; selected values
  must be tied to a snapshot version.
- The handoff/persistence transaction and timeout outcome semantics remain
  blocked on the owner's persistence decision and the Feature 8 contract.
- Feature 2 design approval and the remaining product/contract decisions are
  still required before implementation; Gate 0 is closed.

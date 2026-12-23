# Feature 2 Independent Design Review

## Review scope

Four independent reviewers examined the Feature 2 design from security,
reliability, cost, and simplicity perspectives. Findings below retain their
reviewer-specific numbering. Dispositions describe changes made after review;
items marked deferred remain gates and are not approval to implement.

## Security reviewer

### SEC-1 — High: Guest-access ambiguity

**Finding:** Feature 2 left guest search open despite Feature 1 requiring an
account for every recipe search. An anonymous path could bypass identity and
conversation ownership.

**Disposition — Fixed:** Feature 2 now inherits Feature 1's account-required
policy. The application verifies the signed-in session and resolves
conversations only within that account; missing/foreign context cannot fall
back to guest or unscoped search. The source policy is recorded in
`01-accounts-and-access/2-design/05-guardrails-and-reliability.md` and in
F2-D01.

### SEC-2 — Medium: Unbounded request sizes

**Finding:** Length, item-count, and aggregate-size limits were deferred without
a firm pre-implementation gate, allowing oversized requests to consume
parsing, storage, and search resources.

**Disposition — Fixed with a gate:** The design now requires explicit
server-enforced per-field, item-count, and aggregate ceilings before
implementation; numeric values are recorded as pending in F2-D07.

### SEC-3 — Medium: Request abuse limits

**Finding:** UI duplicate prevention could be bypassed by direct or automated
requests; account and global limits were not firm requirements.

**Disposition — Fixed with a gate:** Per-account rate/concurrency limits and a
global capacity guard are required before dispatch. Numeric thresholds remain
pending in F2-D14 and must be tested server-side.

### SEC-4 — Medium: Optional idempotency

**Finding:** An optional request ID and retry path could repeat work or duplicate
conversation turns after a timeout.

**Disposition — Fixed in design:** A stable idempotency key is now required,
scoped to the verified account, conversation, and operation; retries reuse it,
and correlation IDs are separate. The exact durable location/retention follows
F2-D02 and F2-D08, which block implementation until settled.

### SEC-5 — Medium: Unclear retention of submitted text

**Finding:** The design did not say whether submitted recipe/ingredient text and
cuisine are retained or how Feature 1 privacy controls apply.

**Disposition — Deferred to owner decision:** F2-D02 asks whether/how to save
submitted searches. Its recommendation is to save as a structured conversation
turn and apply Feature 1 ownership, export, deletion, and retention rules, with
clear user disclosure. No persistence implementation should begin before the
owner answers.

## Reliability reviewer

### REL-1 — High: Access policy conflict

**Finding:** The guest-search question contradicted Feature 1's account-required
policy.

**Disposition — Fixed:** See SEC-1. Authentication is required and protected
conversation context is account-scoped.

### REL-2 — High: Search handoff and persistence can diverge

**Finding:** Dispatch and conversation persistence could succeed/fail in
different orders, leaving a recorded turn without a search or a search without
a recorded turn.

**Disposition — Deferred to owner decision:** Feature 1 remains the sole owner
of conversation writes. F2-D02 recommends persisting the user turn first with
the idempotency key, then dispatching; failed dispatch leaves a retryable
recorded turn. The owner must decide whether to persist and approve the order.
The design explicitly blocks implementation of this boundary until then.

### REL-3 — High: Timeout outcome is ambiguous

**Finding:** A lost response could lead to a duplicate handoff because request
identity and terminal/pending semantics were undecided.

**Disposition — Partially fixed; contract decision remains:** Stable
server-enforced idempotency is now mandatory. F2-D05 recommends a synchronous
in-process call with a terminal outcome; an in-progress duplicate must not
dispatch again. Exact timeout/status semantics must be agreed with Feature 8
before implementation.

### REL-4 — Medium: Progress appeared too late

**Finding:** The sequence showed progress after the application response,
contradicting the requirement to show it during a slow request.

**Disposition — Fixed:** The UI shows progress and disables Search immediately
before sending; the busy state clears only on a terminal response. Component
and browser tests cover a delayed response.

### REL-5 — Medium: Cuisine option could go stale

**Finding:** A catalogue snapshot could be promoted between loading cuisine
choices and submitting one.

**Disposition — Fixed:** Cuisine options carry their catalogue snapshot
version. Feature 8 validates a selected cuisine against the pinned active
snapshot; a stale selection is rejected, the options refresh, and ingredient
text is retained.

### REL-6 — Low: Draft recovery after reload was unspecified

**Finding:** An unsent draft could be lost on reload, and a pending submission
could have an uncertain outcome.

**Disposition — Deferred to owner decision:** F2-D13 recommends not persisting
unsent drafts across reloads. Submitted operations recover using the same
idempotency key. Owner confirmation remains pending.

## Cost reviewer

### COST-1 — Medium: Unbounded input and provider work

**Finding:** Requests could trigger disproportionate downstream search or
provider work without input ceilings, rate/concurrency limits, or provider caps.

**Disposition — Fixed with gates:** Input ceilings are required before
implementation; per-account/global request controls are required before
dispatch; provider-call/time caps and cost guards are required before enabling
provider-backed paths. Numeric values remain pending in F2-D07 and F2-D14.

### COST-2 — Medium: Retries could repeat billable work

**Finding:** Timeout retries could repeat web/provider calls and persist
duplicate turns.

**Disposition — Fixed in design:** Required scoped idempotency keys and
server-side deduplication are specified. The persistence location and exact
outcome replay remain gated by F2-D02/F2-D08.

### COST-3 — Low: Spend was hard to attribute

**Finding:** Submission counts and provider usage lacked redacted metrics and
budget alerts.

**Disposition — Fixed with an owner gate:** The design requires redacted
counters for accepted/rejected submissions, retries/deduplications, and
downstream provider usage. Budget thresholds and alerts are recorded in F2-D15
for owner approval with the provider-owning feature.

### COST-4 — Medium: Guest access bypassed account budgets

**Finding:** An anonymous path would weaken account-level limits and increase
automated abuse.

**Disposition — Fixed:** Search requires a signed-in account under Feature 1;
see SEC-1.

## Simplicity reviewer

### SIM-1 — Medium: Competing orchestration boundaries

**Finding:** A new Feature 2 handler appeared to duplicate Feature 1's
application orchestration.

**Disposition — Fixed:** Feature 2 owns the path UI and typed request contract.
Feature 1's existing orchestrator owns authentication, validation,
conversation writes, and dispatch to Feature 8. Feature 2 adds no orchestration
owner or service.

### SIM-2 — Medium: Conversation write ownership/order unclear

**Finding:** A conditional conversation write blurred Feature 1 ownership and
made the success boundary unclear.

**Disposition — Partially fixed; owner decision remains:** Feature 1 is the
only conversation-write owner. Whether to persist and the ordering are captured
as F2-D02, with a recommended persist-before-dispatch flow. Implementation is
blocked pending the owner's answer.

### SIM-3 — Medium: Request shape mixed domain and transport context

**Finding:** Optional path fields allowed invalid combinations, and trusted
conversation context was mixed into the request model.

**Disposition — Fixed:** The domain model is a two-variant discriminated union.
Session/conversation context and idempotency/correlation metadata are separate
from user-entered path fields.

### SIM-4 — Low: Cuisine rules could be duplicated

**Finding:** Cuisine eligibility and minimum-count rules had no clear owner.

**Disposition — Fixed with a pending policy value:** Feature 8's catalogue
boundary owns eligible cuisine options and validation. The numeric cutoff is
pending in F2-D06; Feature 2 only displays the returned options.

### SIM-5 — Low: Hidden cuisine state on path switch

**Finding:** Clearing text but retaining cuisine could reapply a hidden filter
if the user returned to the Ingredients path.

**Disposition — Deferred to owner decision:** F2-D16 recommends clearing the
entire ingredient-path draft, including cuisine. Owner confirmation remains
pending.

## Open items at this planning checkpoint

- Owner answers remain pending for F2-D02–F2-D16; F2-D01 is resolved by
  Feature 1's approved sign-in policy.
- Decide persistence and its ordering with handoff; finalize timeout/terminal
  outcome semantics and idempotency storage with Feature 8.
- Review catalogue cuisine counts and approve the cutoff and stale-choice
  behavior.
- Approve request ceilings, per-account/global limits, provider caps, usage
  metrics, and cost alerts before implementation/provider enablement.
- Decide draft recovery after reload and whether switching paths clears cuisine.
- Feature 2 design approval and the remaining product/contract decisions remain
  required before implementation; Gate 0 runtime is already approved.

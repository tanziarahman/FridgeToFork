# Feature 3 Owner Decisions

## Status

The owner confirmed the product behavior and selected the architecture option
below during planning. Reasons are recorded as stated or as the direct
consequence of the accepted recommendation. The complete design remains a
draft and implementation is not approved.

This register is the source of truth for owner-confirmed product decisions and
pending owner answers. Other Feature 3 documents describe how those decisions
shape boundaries, workflows, guardrails, and tests.

### F3-D01 — Preference ownership

**Question:** Should Feature 3 evaluate all recipe candidates itself, or define
preference behavior while Feature 8 applies it to authoritative recipe data?

**Owner answer:** Feature 3 owns preference definitions, validation, updates,
and behavior; Feature 8 applies preferences to recipe/catalogue data.

**Reason:** This preserves the existing ownership boundary and keeps
nutrition-quality decisions beside the authoritative recipe data.

### F3-D02 — Strict filters versus soft goals

**Owner answer:** Diet and maximum calories are strict filters. A nutrition
goal only affects ranking. Do not silently relax a strict filter when no
candidate qualifies.

**Reason:** The user must be able to distinguish a requirement from a
preference and must not receive results that violate an explicit limit without
choosing that change.

### F3-D03 — First-version preference fields

**Owner answer:** Include Any/vegetarian/non-vegetarian, an optional maximum
calories-per-serving value, and one nutrition goal at a time: high protein, low
carb, or low fat. Defer time, servings, allergy/health, vegan, pescatarian, and
other categories.

**Reason:** Keep the first version focused on the existing inventory and avoid
adding unsupported dietary claims or extra constraints.

### F3-D04 — Preference persistence scope

**Owner answer:** Store preferences with the conversation. Reopening that
conversation restores them; a new conversation starts fresh. Do not store
account-wide defaults.

**Reason:** This follows the project’s conversation-scoped data boundary and
avoids cross-conversation personalization.

### F3-D05 — Updating a preference

**Owner answer:** Replacing a setting replaces only that field; preserve other
current choices and rerun the search. A user-approved relaxation also updates
the conversation’s current preference.

**Reason:** A change to one choice should not unexpectedly clear unrelated
choices; an accepted relaxation should remain visible and consistent in the
conversation.

### F3-D06 — Nutrition-goal semantics

**Owner answer:** Allow one nutrition goal at a time. Do not define a
pass/fail threshold; use reliable per-serving values to rank comparable
candidates. Keep dish relevance or ingredient fit ahead of the soft goal.

**Reason:** This avoids inventing nutritional cutoffs and prevents a soft goal
from elevating a poor search match above a strong one.

### F3-D07 — Unknown or estimated nutrition

**Owner answer:** A recipe with estimated calories does not count as meeting a
strict calorie limit. A recipe with missing goal-nutrient data may remain
eligible if it meets strict filters, but ranks after comparable candidates
with reliable data and receives no goal-match claim. Unverified web recipes
may be shown separately but must not be presented as meeting a strict limit.

**Reason:** Preserve useful candidates without overstating data quality.

### F3-D08 — Unknown diet classification

**Owner answer:** An unknown or uncertain diet label does not count as meeting
a selected diet filter; if shown, it must be clearly separated as unverified.

**Reason:** Do not imply that a recipe satisfies a dietary choice when the
catalogue cannot substantiate it.

### F3-D09 — No-match relaxation

**Owner answer:** Ask the user before relaxing a strict filter. Explain which
filters could be changed and let the user choose; change only the selected
setting. If the user declines, preserve current preferences.

**Reason:** Preserve user control over strict requirements.

### F3-D10 — Suggested calorie relaxation

**Owner answer:** When the user chooses to relax the calorie limit, suggest the
lowest verified per-serving limit that would admit a nearby candidate, explain
the change, and wait for confirmation.

**Reason:** Avoid arbitrary increments and require the user's explicit
agreement before changing a strict numeric limit.

### F3-D11 — Preference-only web fallback

**Owner answer:** Do not trigger web search solely because preferences leave no
local matches. Keep the existing dish-name fallback when there is no plausible
local dish candidate; a local candidate that fails a strict preference does not
by itself trigger web fallback. Web candidates follow the same preference
evidence rules and may be shown as unverified, but never as satisfying a strict
filter when the data is unknown.

**Reason:** Web nutrition and diet data may be unverified and cannot be treated
as satisfying strict preferences.

### F3-D12 — User-facing distinction

**Owner answer:** Clearly label strict requirements separately from soft
nutrition goals, for example **Must meet** and **Prioritize**.

**Reason:** Prevent users from mistaking a ranking preference for a guarantee.

### F3-D13 — Verified diet classification

**Owner answer:** Only an explicitly verified Feature 8 diet classification
counts as meeting a selected diet filter. Missing or uncertain data stays
unverified; Feature 3 does not infer a classification from recipe names or
ingredient text.

**Reason:** Strict dietary filtering must rely on the recipe data owner’s
verified status, not an unsupported inference.

### F3-D14 — Calorie input bounds

**Owner answer:** Accept whole-number kcal per serving from 1 through 5,000.

**Reason:** A bounded integer value keeps the input clear and allows
server-side validation.

### F3-D15 — Skip and clear behavior

**Owner answer:** Skip does not clear preferences already saved in the current
conversation. Provide a separate per-field clear action; a new conversation
still starts without preferences.

**Reason:** Skipping an interaction should not silently erase saved choices;
clearing remains explicit and targeted.

### F3-D16 — Calorie-relaxation evidence

**Owner answer:** Offer only currently selected strict filters as relaxation
choices, one at a time. A suggested calorie value must come from a relevant
candidate that satisfies all other active strict filters and has reliable
per-serving calories; use that candidate's value and wait for confirmation.

**Reason:** The suggested change should be evidence-based, preserve other
requirements, and remain under the user's control.

## Open decisions

The items below are recorded for owner review. Recommendations are proposals,
not owner-approved decisions. When answered, record the answer and reason here,
then update the linked design/open-items documents.

### F3-D17 — Verified diet classification criteria

**Question:** What evidence makes a Feature 8 diet classification verified for
the strict vegetarian/non-vegetarian filter?

**Recommended answer:** Feature 8 should mark a diet label verified only from
an explicit, normalized source-dataset label that passes an approved mapping
and data-quality review. Missing, ambiguous, or conflicting labels stay
`UNKNOWN`; Feature 3 must not infer diet from a recipe name or ingredient text.

**Owner answer:** Pending.

**Owner reason:** Pending.

### F3-D18 — Preference and evidence contract

**Question:** What contract should carry preferences and match evidence across
Features 1, 3, 4, 5, 6, and 8?

**Recommended answer:** Feature 3 owns the normalized preference schema and
revision semantics; Feature 1 owns conversation persistence and orchestration;
Feature 8 returns per-candidate evidence for each strict filter and data
quality; Features 4/5 pass it through unchanged; Feature 6 displays it without
recalculation. Freeze the exact fields and types in one shared contract before
implementation.

**Owner answer:** Feature 3 owns the normalized preference schema and revision
semantics; Feature 1 owns conversation persistence and orchestration; Feature 8
applies preferences to authoritative recipe data and returns per-candidate
evidence; Features 4/5 pass that evidence through unchanged; Feature 6 displays
it without recalculation.

**Owner reason:** The data owner applies authoritative filters, while the
search and presentation features retain their own boundaries. Freeze exact
fields and types in one shared contract before implementation.

**Date:** 2026-12-23.

### F3-D19 — Reconcile dish-name web fallback

**Question:** How should the Feature 8 web-fallback draft be aligned with the
confirmed Feature 3 preference-only no-match behavior?

**Recommended answer:** Keep the Feature 5 trigger: web fallback is allowed
when no plausible local dish candidate exists, but not solely because a local
candidate fails an active preference. Web candidates carry the same explicit
preference evidence and cannot be marked as satisfying a strict filter when
that evidence is unknown.

**Owner answer:** No web fallback solely because a plausible local dish
candidate fails an active strict preference. Web fallback is allowed only when
there is no plausible local dish candidate. This follows F3-D11; Feature 8's
draft must match it.

**Owner reason:** Web diet/nutrition data may be unverified and must not be
treated as satisfying strict preferences.

### F3-D20 — Feature 6 display of preference evidence

**Question:** How should Feature 6 render reliable, estimated, unknown, and
unverified preference evidence?

**Recommended answer:** Show a strict-filter match only when upstream evidence
is `MATCH`; label `UNKNOWN`/estimated data explicitly and separate it from
strict matches. Do not display a pass/fail badge for a soft nutrition goal;
the goal only changes ordering among comparable candidates with reliable data.

**Owner answer:** Pending.

**Owner reason:** Pending.

### F3-D21 — Preference export, deletion, and retention

**Question:** How should conversation preferences follow Feature 1's
conversation export/deletion and provider-retention policies?

**Recommended answer:** Treat preference values as conversation-owned data:
include them only in the export scope the owner approves and delete them with
the conversation/account according to Feature 1's lifecycle. The demo has no
app-managed backup/restore service; provider-side retention follows Feature 1's
disclosure and deletion policy. Do not create a separate retention policy for
Feature 3.

**Owner answer:** Pending with Feature 1's data-lifecycle decisions.

**Owner reason:** Pending.

### F3-D22 — Shared runtime and containers

**Question:** What runtime and containers should Feature 3 add?

**Recommended answer:** Reuse Feature 1's approved Gate 0 runtime, Docker app,
database, and test profile. Feature 3 adds no cache, worker, provider, or
separate service. Provider-specific environment names remain open.

**Owner answer:** Reuse the approved Feature 1 Gate 0 runtime: Python 3.12,
FastAPI/Uvicorn, PostgreSQL 16, pytest, and the shared Docker app/database/test
profile. Feature 3 adds no service, cache, worker, or provider. The UI
framework and external providers remain open.

**Owner reason:** Gate 0 was approved on 2026-12-15; features should reuse its
foundation rather than wait for a new stack decision.

**Date:** 2026-12-23.

### F3-D23 — Calculated estimates and strict calorie matches

**Question:** Feature 8 describes recipe-level nutrition as calculated
estimates, while Feature 3 currently says estimated calories cannot satisfy a
strict maximum. Does a quality-gated calculated estimate qualify?

**Recommended answer:** No calculated-but-estimated calorie value satisfies a
strict maximum-calorie filter, regardless of other quality checks. Keep
calculation provenance separate from eligibility; estimates may be shown with
their provenance but must not be presented as meeting a strict limit.

**Owner answer:** No calculated-but-estimated calorie value qualifies for a
strict maximum-calorie filter, even when it passes other quality checks.

**Owner reason:** Estimated values may be shown with their provenance, but a
strict limit must not be presented as met by an estimate.

**Date:** 2026-12-23.

### F3-D24 — Repeated edits and search workload limits

**Question:** What limits should apply to repeated preference edits, search
reruns, and repeated user-approved relaxation attempts?

**Recommended answer:** Inherit Feature 1's per-account and global request
limits and the existing Feature 5/8 provider budgets. Coalesce rapid
superseding edits, deduplicate unchanged external operations, and require a
new explicit user action before another relaxation. Set numeric limits in the
shared Feature 1/provider budget decisions; do not add a Feature 3-specific
provider or quota system.

**Owner answer:** Pending with Feature 1/5/8 request-limit decisions.

**Owner reason:** Pending.

See the [Open Decisions Summary](../2-design/10-open-decisions.md) for the
short list of remaining work. Owner-approved behavior does not approve the
complete design or authorize implementation.

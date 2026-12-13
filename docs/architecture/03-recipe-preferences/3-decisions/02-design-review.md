# Feature 3 — Independent Design Review

**Review date:** 2026-12-13  
**Scope:** Feature 3 discovery/design/decision documents before the revisions
listed below.  
**Reviewers:** Independent security, reliability, cost, and simplicity
reviewers; all reviews were read-only.  
**Disposition rule:** A finding is marked fixed only when the Feature 3 design
now states the correction. Cross-feature dependencies and owner decisions
remain deferred; no implementation is claimed.

## Summary

- **No Critical findings.**
- **High findings:** 3 deferred pending owner/data-contract decisions or
  cross-feature alignment.
- **Medium/Low findings:** design fixes applied or explicitly deferred below.
- The design remains a **draft for owner review**. Do not implement until the
  owner approves the full design and the open cross-feature gates are resolved.
- All edits from this review are within `docs/architecture/03-recipe-preferences/`.

## Security reviewer

1. **HIGH — Estimated versus quality-eligible calories were ambiguous.**  
   **Evidence:** `2-design/02-system-architecture.md`, “Preference application
   order”; `2-design/03-domain-model.md`, “Candidate semantics.” Feature 8
   describes recipe nutrition as calculated estimates, while Feature 3 says
   estimated calories cannot satisfy a strict maximum. Without separating
   calculation provenance from quality eligibility, the filter could either
   reject every candidate or overstate what an estimate proves.  
   **Disposition — Deferred to owner decision F3-D23.** The design now makes
   the ambiguity explicit, retains the conservative current rule, and blocks
   the strict-match contract from being frozen until the owner and Feature 8
   resolve it. The decision register recommends separate provenance and
   quality-eligibility dimensions with estimated wording preserved.

2. **HIGH — Verified diet classification criteria were not defined.**  
   **Evidence:** `1-discovery/01-discovery-notes.md`, “Open discovery items”;
   `2-design/10-open-decisions.md`. The strict diet filter depends on a
   verified label, but source provenance and review criteria remain open.  
   **Disposition — Deferred to F3-D17 / Feature 8.** Missing, ambiguous, or
   uncertain labels remain unverified and cannot satisfy the filter. The
   owner-decision register recommends an explicit normalized source label with
   approved mapping and review; implementation is blocked on Feature 8's
   evidence contract.

3. **HIGH — Feature 3 and Feature 8 web-fallback rules conflict.**  
   **Evidence:** `2-design/02-system-architecture.md`, “Web fallback and
   result-status integration”; `2-design/10-open-decisions.md`. Feature 3
   excludes preference-only fallback, while the Feature 8 draft allows fallback
   when no candidate satisfies hard constraints.  
   **Disposition — Deferred to cross-feature alignment F3-D19.** Feature 3
   records the owner's rule and adds a contract-test requirement. The Feature 8
   draft was not edited because the review was scoped to the Feature 3 folder.

4. **MEDIUM — Stale preference writes and relaxation confirmations could race.**  
   **Evidence:** `2-design/03-domain-model.md`, “Updates”;
   `2-design/04-workflows.md`, “Change a preference” and “Ask before relaxing.”
   Separate read/merge/write steps could lose a concurrent update, and a
   calorie proposal could be confirmed after its evidence became stale.  
   **Disposition — Fixed in the Feature 3 design.** Writes compare the expected
   revision and increment it atomically; ambiguous acknowledgements are
   reconciled through Feature 1's operation/idempotency mechanism. A proposal
   is bound to the conversation, preference revision, search generation, and
   catalogue snapshot, which are revalidated at confirmation. Required tests
   are listed in `2-design/07-testing-strategy.md`.

5. **MEDIUM — Preference export, deletion, and backup retention were not
   finalized.**  
   **Evidence:** `2-design/05-guardrails-and-security.md`, “Ownership and
   privacy”; `2-design/10-open-decisions.md`. Diet preferences can be
   potentially sensitive conversation data.  
   **Disposition — Deferred to F3-D21 / Feature 1.** The design explicitly
   treats preferences as conversation data and disallows unrelated logging or
   context leakage. Export scope, backup expiry, and retention follow Feature
   1's owner decisions and remain open.

6. **MEDIUM — Repeated edits/searches had no explicit workload boundary.**  
   **Evidence:** `2-design/04-workflows.md`, “Change a preference”;
   `2-design/06-reliability-and-scalability.md`, “Capacity.” Rapid changes
   could cause repeated searches or provider work.  
   **Disposition — Addressed at design level; numeric limits deferred to
   F3-D24.** The design requires coalescing rapid superseding edits where
   practical and inheriting Feature 1/5/8 limits, idempotency, and budgets.

## Reliability reviewer

1. **HIGH — Concurrent preference updates were not guaranteed atomic.**  
   **Evidence:** `2-design/03-domain-model.md`, “Updates”;
   `2-design/04-workflows.md`, “Change a preference.”  
   **Disposition — Fixed.** The domain and workflow require an atomic
   compare-and-update of the expected revision, with the increment in the same
   commit. The tests cover concurrent edits and a lost commit acknowledgement.

2. **MEDIUM — Same-revision searches could complete out of order.**  
   **Evidence:** `2-design/06-reliability-and-scalability.md`, “Consistency”;
   `2-design/04-workflows.md`.  
   **Disposition — Fixed.** Feature 1 advances the request/search generation
   for every dispatched intent, even when preferences do not change. Results
   are accepted only when both generation and preference revision still match.

3. **MEDIUM — A relaxation proposal could become stale before confirmation.**  
   **Evidence:** `2-design/04-workflows.md`, “Ask before relaxing a strict
   filter.”  
   **Disposition — Fixed.** The proposal is bound to its conversation,
   preference revision, request generation, and catalogue snapshot; Feature 1
   revalidates the binding before saving the confirmed update.

4. **MEDIUM — Search failure after a successful preference save could leave
   misleading old results visible.**  
   **Evidence:** `2-design/04-workflows.md`, “Change a preference”;
   `2-design/06-reliability-and-scalability.md`, “Failure behavior.”  
   **Disposition — Fixed.** The preference remains saved, but prior results
   must be marked stale against the new revision. Retry searches with the saved
   preference; do not replay the update.

5. **MEDIUM — “Reliable” and “estimated” nutrition statuses were not
   distinguished.**  
   **Evidence:** `2-design/02-system-architecture.md`;
   `2-design/03-domain-model.md`; `2-design/10-open-decisions.md`.  
   **Disposition — Deferred to F3-D23.** The design now requires Feature 8's
   shared contract to separate calculation provenance from quality eligibility.
   Contract tests must cover supported status combinations before the strict
   calorie predicate is enabled.

6. **MEDIUM — The fallback-policy conflict could yield inconsistent behavior.**  
   **Evidence:** `2-design/02-system-architecture.md`, “Web fallback and
   result-status integration”; `2-design/10-open-decisions.md`.  
   **Disposition — Deferred to F3-D19.** The Feature 3 rule remains explicit:
   a preference-only no-match does not invoke web fallback. The Feature 1/5/8
   contract and Feature 8 draft must align before implementation.

## Cost reviewer

1. **MEDIUM — Preference edits could repeat local and provider work.**  
   **Evidence:** `2-design/04-workflows.md`, “Change a preference”;
   `2-design/06-reliability-and-scalability.md`, “Search and provider
   behavior.”  
   **Disposition — Addressed at design level; budgets remain open in
   F3-D24.** Coalesce rapid superseding edits where practical and reuse
   existing cache, idempotency, quotas, and provider budgets.

2. **MEDIUM — The fallback conflict could cause avoidable provider spend.**  
   **Evidence:** `2-design/02-system-architecture.md`, “Web fallback and
   result-status integration”; `2-design/10-open-decisions.md`.  
   **Disposition — Deferred to F3-D19.** Keep the preference-only no-fallback
   rule and block integration until Features 1/5/8 agree. No dollar estimate is
   claimed because providers and prices are unselected.

3. **LOW — Exact preference values could create high-cardinality telemetry.**  
   **Evidence:** `2-design/06-reliability-and-scalability.md`, “Operational
   signals”; calorie limits have many possible values.  
   **Disposition — Fixed.** Metrics use bounded categories (diet, goal, or
   whether a calorie limit is present), not exact values or raw preference
   content.

4. **MEDIUM — Cross-feature contract coordination could create implementation
   rework.**  
   **Evidence:** `2-design/00-options-and-decision.md`, Option B;
   `2-design/03-domain-model.md`, “Search handoff.”  
   **Disposition — Deferred to F3-D18.** Freeze one shared preference/evidence
   contract across Features 1, 3, 4, 5, 6, and 8 before implementation. This
   remains a prerequisite, not a Feature 3-specific service.

## Simplicity reviewer

1. **HIGH — Feature 3 specified Feature 8's candidate-evidence schema.**  
   **Evidence:** Original `2-design/03-domain-model.md`, “Search contract,” and
   `02-system-architecture.md`.  
   **Disposition — Fixed.** Feature 3 now defines only its normalized input and
   strict/soft semantics. Feature 8 owns candidate evaluation/evidence;
   Features 4/5 pass it through. Exact fields remain in F3-D18.

2. **MEDIUM — Feature 3 appeared to own the relaxation interaction.**  
   **Evidence:** Original `2-design/04-workflows.md`, “Ask before relaxing.”  
   **Disposition — Fixed.** Feature 1 owns UI/orchestration and derives
   available choices from existing preferences and Feature 8 evidence.
   Feature 3 validates and merges the selected change.

3. **MEDIUM — The roadmap treated settled bounds and Skip/clear choices as
   unresolved.**  
   **Evidence:** Original `2-design/08-implementation-roadmap.md`,
   “Proposed phases.”  
   **Disposition — Fixed.** The roadmap now lists remaining cross-feature
   gates and refers only to the approved per-field clear behavior.

4. **MEDIUM — Product decisions were repeated in several documents.**  
   **Evidence:** Discovery, design, decision, test, and open-decision documents.  
   **Disposition — Partially addressed.** The owner register is now named the
   source of truth; the duplicated “Explicitly settled” section was removed
   from `10-open-decisions.md`. Some concise restatement remains necessary for
   guardrails and tests to be independently usable.

5. **LOW — Feature 3 appeared to define a second search-generation mechanism.**  
   **Evidence:** `2-design/03-domain-model.md`,
   `05-guardrails-and-security.md`, and `06-reliability-and-scalability.md`.  
   **Disposition — Fixed.** Feature 3 retains only the preference revision.
   Feature 1 owns request/search generation and advances it for each search.

6. **LOW — The Docker plan made the shared test profile look like a new
   Feature 3 service.**  
   **Evidence:** `2-design/09-docker-runtime.md`, “Containers.”  
   **Disposition — Fixed.** The container table lists only the reused app and
   database. Tests use Feature 1's existing test profile; Feature 3 adds no
   container.

## Short open-items list

- Resolve F3-D17 (diet verification) and F3-D18 (shared preference/evidence
  contract).
- Align Feature 8's fallback draft with F3-D11/F3-D19 before implementation.
- Decide Feature 6 status presentation (F3-D20) and Feature 1 lifecycle policy
  (F3-D21).
- Resolve shared runtime/limits (F3-D22/F3-D24) and estimate eligibility
  (F3-D23).
- Obtain owner approval of the complete design and a separate build plan before
  implementation.

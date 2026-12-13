# Slice 5 — User-Approved Filter Relaxation

**Risk:** Highest — a stale or implicit relaxation could violate user intent or
show results against preferences that were not approved.

**Depends on:** Slices 2–4 and Gates 1–5. Both search paths must return the
approved no-match/evidence outcomes. The proposal and confirmation contract
must be frozen before implementation.

## Behavior

When no recipe qualifies for selected strict filters, Feature 1 shows the user
which currently selected filter(s) may be changed. The application never
relaxes a filter automatically.

The user may keep the current settings or select one strict-filter change.
Clearing a diet filter changes it to **Any**. If the user chooses to raise the
calorie limit, Feature 8 may propose the per-serving calorie value of a relevant
candidate only when that candidate satisfies all other active strict filters
and has evidence allowed by the resolved F3-D23 contract. The user must confirm
the proposal.

Bind a proposal to its conversation, preference revision, Feature 1 search
generation, and Feature 8 catalogue snapshot. Revalidate those bindings and
conversation ownership at confirmation. Persist only the user-approved change
with an atomic revision comparison; then rerun the search. If saving succeeds
but search fails, show prior results as stale and offer retry without replaying
the preference update. If the user declines or keeps current filters, do not
change preferences or rerun with looser constraints.

## Files it may touch

Logical boundaries, with exact paths frozen at Gate 0:

- Feature 1 no-match UI/orchestration and search-generation validation.
- Feature 3 validation/merge policy for the selected change.
- Feature 8 candidate evidence for a suggested calorie limit.
- Feature 1 conversation preference repository for atomic expected-revision
  update and ambiguous-commit reconciliation.
- Feature 6 result state only as needed to mark results stale after a saved
  preference change whose rerun fails.
- Unit, contract, component, and browser tests under the selected test layout.

Feature 1 owns the prompts and interaction; Feature 3 does not become an
orchestration service.

## Tests — errors first

1. The app does not change any filter before an explicit user selection.
2. Declining a relaxation leaves stored preferences unchanged and does not
   dispatch a search with looser filters.
3. A calorie proposal with unknown or quality-gate-failing evidence is not
   offered. If F3-D23 permits a quality-gated calculated estimate, its
   estimated provenance is disclosed and confirmation is still required.
4. Confirmation from a foreign conversation, stale preference revision,
   superseded search generation, or changed catalogue snapshot is rejected.
5. Concurrent updates cannot overwrite the confirmed change; an ambiguous
   commit is reconciled without applying it twice.
6. Search failure after a successful save marks previous results stale; retry
   does not repeat the preference mutation.
7. Repeated relaxation attempts and rapid edits remain within Feature 1/5/8
   request limits; duplicate external work is coalesced or reused when safe.
8. For valid evidence, the user confirms one proposed calorie value or clears
   one diet filter; only that setting changes and the new result set uses the
   updated preference revision.
9. A second no-match after a confirmed relaxation offers remaining user choices
   but does not apply them automatically.

## Done checklist

- [ ] Gates 1–5 are recorded and all proposal evidence fields are frozen.
- [ ] Feature 1 owns user interaction, search generation, and authorization.
- [ ] Feature 3 validates only the selected update; Feature 8 supplies
  authoritative candidate evidence.
- [ ] Proposal bindings are revalidated at confirmation.
- [ ] Preference persistence is atomic and ambiguous outcomes are reconciled.
- [ ] Previous results cannot appear current after a saved update/search failure.
- [ ] Rate limits and provider budgets are inherited; no duplicate provider
  work is introduced.
- [ ] Focused tests, full Docker suite, and browser journey pass.

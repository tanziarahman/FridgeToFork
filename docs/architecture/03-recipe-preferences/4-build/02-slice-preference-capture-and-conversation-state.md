# Slice 2 — Preference Capture and Conversation State

**Risk:** High — establishes authenticated conversation-scoped state and
atomic updates before search integration.

**Depends on:** Slice 1 and Gate 1. Do not implement until the Feature 1/3
preference persistence, revision, clear, and lifecycle contract is approved.

## Behavior

A signed-in user can set and view the current conversation's preferences:

- diet: **Any**, **vegetarian**, or **non-vegetarian**;
- optional whole-number calorie limit from **1 through 5,000 kcal per
  serving**;
- zero or one nutrition goal: **high protein**, **low carb**, or **low fat**.

The UI labels strict filters **Must meet** and the nutrition goal
**Prioritize**. Preferences are saved with the owned conversation and restored
when it is reopened. A new conversation starts with Any diet and no calorie
limit or nutrition goal. Skip does not clear saved choices; a per-field clear
only clears the selected setting. Updating one field preserves the others.

Feature 3 validates and merges preference values. Feature 1 owns authentication,
conversation authorization, persistence, the UI, and orchestration. Persist
updates atomically against the expected preference revision; stale writes do
not overwrite current values.

## Files it may touch

Logical boundaries, with exact paths frozen at Gate 0:

- Feature 1 preference controls and conversation view-model/state.
- Feature 1 conversation persistence/repository and migration only if the
  approved shared schema does not yet support conversation-owned preferences.
- Feature 3 preference value/validation/partial-update policy module.
- Feature 1/3 preference contract.
- Unit tests for Feature 3 validation/merge; component and authorization tests
  for Feature 1 conversation state.

Do not add account-wide preference storage, a Feature 3 database/service, or
search logic in this slice.

## Tests — errors first

1. Missing/expired identity and a foreign conversation cannot read or mutate
   preferences.
2. Unsupported diet/goal values, multiple simultaneous nutrition goals,
   decimal/non-finite calories, and calorie values outside 1–5,000 are rejected
   without changing saved state.
3. A stale preference revision is rejected; two concurrent edits cannot
   silently lose one another's fields.
4. A lost database acknowledgement is reconciled without applying the partial
   update twice.
5. A persistence failure does not display an unsaved value as current or
   dispatch a search.
6. A valid partial update changes only the supplied field and increments the
   revision atomically.
7. Reopening the same conversation restores choices; a new conversation starts
   with defaults. Skip preserves saved values; a per-field clear resets only
   that field.
8. Conversation deletion removes its preference state, and export behavior
   follows the owner-approved Feature 1 lifecycle contract.

## Done checklist

- [ ] Gate 1 is recorded, including ownership, revision, explicit-clear,
  export/deletion, and ambiguous-commit behavior.
- [ ] Feature 1 remains the sole owner of conversation persistence and access
  checks.
- [ ] Feature 3 accepts only the confirmed enum and calorie values.
- [ ] Preference update and revision increment are one atomic conditional
  operation.
- [ ] Skip, clear, reopen, and new-conversation behavior match the decision
  register.
- [ ] Unit/component/contract tests pass in Docker.

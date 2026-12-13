# Slice 3 — Preferences in Ingredient Search

**Risk:** High — combines strict filtering, search relevance, nutrition
eligibility, and a cross-feature candidate contract.

**Depends on:** Slice 2 and Gates 2–3. Feature 8's verified-diet and
nutrition-eligibility contract must be approved; Features 4/6 must agree on
request and result evidence before implementation.

## Behavior

When a user searches by available ingredients, Feature 1 passes the saved
preference set and revision through Feature 4 to Feature 8. Feature 8 applies
strict diet/calorie filters using its authoritative data, then applies an
eligible soft nutrition goal only after primary ingredient fit. Feature 4
preserves Feature 8's evidence; Feature 6 renders it without recalculation.

Unknown diet status does not count as a diet match. Nutrition values and
calorie-match eligibility follow the owner-approved F3-D23/Feature 8 contract;
until that contract is settled, no implementation may promote estimated or
unknown values to strict matches. Ingredient search remains local-only.

## Files it may touch

Logical boundaries, with exact paths frozen at Gate 0:

- Feature 1 typed search request/orchestrator to attach the saved
  `PreferenceSearchContext` and active request generation.
- Feature 3 contract/policy only if needed to expose the approved normalized
  preference input.
- Feature 4 ingredient-search adapter to pass the preferences and preserve
  Feature 8 evidence.
- Feature 8 catalogue/quality module, owned by Feature 8, to apply the approved
  filters and eligible soft-goal ordering.
- Feature 6 result contract/view only as needed to render upstream statuses;
  do not implement matching/ranking in the view.
- Contract, component, and integration tests under the stack-selected layout.

Do not duplicate Feature 8's data-quality gate or add an ingredient-search
fallback to the web.

## Tests — errors first

1. Missing/foreign conversation or stale preference revision is rejected before
   catalogue access.
2. Feature 8/database failure is distinct from a legitimate zero-match result.
3. A diet label that is unknown or not verified does not satisfy a selected
   diet filter.
4. Estimated/unknown calorie combinations follow the approved F3-D23 contract;
   failing or unknown quality status never becomes a strict match.
5. A preference-only no-match remains local-only and does not trigger web
   search or automatic relaxation.
6. A valid calorie/diet filter is applied before the soft goal; ingredient-fit
   ordering stays ahead of nutrition-goal ordering.
7. Missing soft-goal nutrient data does not create a goal-match claim and does
   not erase a candidate that meets all strict filters.
8. Feature 4 passes Feature 8's preference evidence to Feature 6 unchanged.

## Done checklist

- [ ] Gates 2–3 are recorded and the shared request/evidence contract is frozen.
- [ ] Feature 8 remains the only owner of recipe-quality evaluation.
- [ ] Ingredient fit remains primary; soft-goal ranking is secondary.
- [ ] Unknown/estimated results use the approved explicit status and never
  become unsupported strict matches.
- [ ] Ingredient no-match behavior remains local-only and user-controlled.
- [ ] Focused contract/component/integration tests pass in Docker.

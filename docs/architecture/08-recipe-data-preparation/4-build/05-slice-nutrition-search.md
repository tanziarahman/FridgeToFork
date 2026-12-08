# Slice 5 — Nutrition Display and Search

**Risk:** High — nutrition values directly affect user-visible hard limits
and rankings.

**Depends on:** Slices 2–4 and Gate 3.

## Behavior

When nutrition is not requested, the app does not filter or rank by it; it
may show nutrition as optional estimated information. When the user asks for
nutrition, parse an explicit goal, upper/lower limit, or range; clarify
ambiguous requests. Apply hard constraints only to recipes passing the strict
quality gate. Rank full main-ingredient matches before partials and apply
qualitative goals as soft ranking. If no exact match exists, show the closest
candidate as a near-miss and state which condition it fails.

## Files it may touch

- Nutrition-quality eligibility and nutrient-specific completeness module
  under `src/catalog/nutrition/`.
- Deterministic constraint parser and ranking adapter under
  `src/catalog/search/`.
- Recipe result/detail UI fields for optional values, estimates, quality
  labels, and near-miss explanations.
- Data-contract changes for quality status only if required by Gate 3.
- Tests under `tests/catalog/nutrition/`, `tests/catalog/search/`, and
  corresponding browser journeys.

## Tests — errors first

1. Ambiguous number/operator (“around 400” vs “under 400”) requests
   clarification rather than assuming a hard bound.
2. Missing servings, missing requested nutrient, assumed/default/missing
   ingredient weights, unapproved mappings, or review/outlier flags make a
   recipe ineligible for hard matching.
3. Unknown nutrient data remains unknown; it is not converted into zero.
4. A candidate violating a hard limit is never presented as a match; if shown
   as the closest result, it is labeled a near-miss and the violation is
   stated.
5. Without an explicit nutrition request, nutrition does not affect search
   inclusion or ranking.
6. With eligible data, hard filters apply first; full main-ingredient matches
   then rank ahead of partial matches; requested soft goals order the
   remaining candidates.

## Done checklist

- [ ] Gate 3's precise nutrient/quantity and mapping criteria are recorded.
- [ ] `calories_complete` alone is never the hard-match gate.
- [ ] Hard limits are never silently relaxed.
- [ ] Optional nutrition display is labeled as estimated and respects quality
  status.
- [ ] Near-miss messaging identifies the unmet threshold.
- [ ] Unit, integration, and browser tests cover errors before success.


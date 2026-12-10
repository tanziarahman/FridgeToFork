# Slice 2 — Initial Grouped Results

## Goal

Render the first page of reliable candidates from Features 4/5 as source-clear
result cards without changing their ranking.

## Behavior

- Consume the candidate list and status returned through Feature 1.
- Keep source-scoped results/none/pending/unavailable outcomes distinct.
- If a source is pending, show its status and retain the opaque operation-status
  reference for Feature 1 reconciliation; do not start a duplicate search.
- Group local candidates under **Local** and validated web candidates under
  **From the web**; the one-page grouped layout is provisional pending F6-D04.
- Preserve the order returned within each source group.
- Show up to three reliable candidates initially. The recommended cap is three
  total, but F6-D05 is still open; do not fill unused slots with weak candidates.
- Use the flowchart fields as the starting card content: image, recipe name,
  cooking time, calories/status, and whether required ingredients are all
  present or how many are missing.
- Label estimated calories as estimated and missing calories as unavailable.
- Show source and match-quality status only when supplied by Features 4/5.
- Render uncertain/near-miss/similar candidates in a separate **Other
  possibilities** section after reliable results; do not count them toward the
  initial limit.
- Use the explicit reliability/display classification supplied by Feature 4/5;
  do not infer it from raw scores or card fields.

## Files it may touch

Logical boundaries, with exact paths frozen at Gate 0:

- `src/ui/search-results/` — result sections, cards, and initial list state.
- Feature 1's existing view-model/route only as needed to pass the structured
  result contract; do not add a separate result handler/service.
- `src/contracts/` only if the shared candidate contract is missing; coordinate
  with Features 4/5/7 rather than redefining their fields.
- `tests/ui/search-results/` and contract/component tests under the established
  test layout.

Do not modify Feature 4/5 matching or ranking logic.

## Tests — errors first

1. Missing/invalid candidate ID, source, or required card data is not rendered
   as a valid recipe card.
2. Missing calories display **unavailable**, not zero; estimated calories are
   labeled estimated.
3. Web candidates without validated source attribution are rejected from the
   web section.
4. Weak/unreliable candidates do not fill the initial result limit.
5. Candidate order from Features 4/5 is preserved within the corresponding
   section.
6. With fewer than three reliable candidates, render fewer cards.
7. With local and web candidates, render separate source sections and show
   **From the web** for web candidates.
8. Uncertain/near-miss/similar candidates appear only under **Other
   possibilities** and do not increase the reliable count.
9. An absent/unknown reliability classification is not silently treated as
   reliable.
10. A pending source is visibly pending and can be reconciled without a new
    search dispatch.
9. An absent/unknown reliability classification is not silently treated as
   reliable.

## Done checklist

- [ ] F6-D04/F6-D05 layout and initial-count decisions are approved.
- [ ] Candidate contract is agreed with Features 4/5 and preserves source,
  quality, nutrition, and ingredient-match status.
- [ ] Cards show only verified fields and preserve upstream ranking.
- [ ] F6-D10 separation is applied consistently; no uncertain/near-miss item is
  presented as a reliable match.
- [ ] F6-D12 status mapping is supplied by Features 4/5 and rendered without
  local recalculation.
- [ ] F6-D13/F6-D14 source outcome and pending-operation contracts are agreed
  with Features 1/4/5.
- [ ] F6-D12 status mapping is provided by Features 4/5 and rendered without
  local recalculation.
- [ ] Feature 6 does not calculate ranking, nutrition, or ingredient matches.
- [ ] Focused contract/component tests pass in Docker.

## Open items before execution

- Close Gate 1–2 for candidate fields, source grouping, initial result cap, and
  preference indicators.
- Approve the Feature 6 design before implementation.

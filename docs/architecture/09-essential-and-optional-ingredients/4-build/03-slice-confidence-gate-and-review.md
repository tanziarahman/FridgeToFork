# Slice 3 — Confidence Gate and Operator Review

**Risk:** Medium-high — the gate is the only thing between model guesses and
confirmed catalogue labels.

**Depends on:** Slice 2 and Gate 1.

## Behavior

Classifier output passes the F9-D04/D05 gate: structurally invalid output
(one bounded retry, then rejected), confidence ≥0.85 approved, 0.60–0.84
pending, <0.60 rejected. Pending/rejected items appear in the review report
with dish, ingredient lines, draft labels, and confidence. The operator
records approve/reject decisions through the data-prep step; approved-by-
review labels are stored as `manual_review`. A recipe counts as fully
classified only when every ingredient is approved.

## Files it may touch

- Feature 9 validation/gate policy (thresholds, retry, routing).
- Report contents for pending items; data-prep review-decision step.
- Label rows' review-state transitions under Feature 8 storage.
- Unit tests for gate bands; integration tests for review application.

## Tests — errors first

1. Missing/extra/duplicate ingredients, bad enum, or out-of-range confidence
   never become approved.
2. Malformed output after one retry lands in the review queue untouched.
3. Boundary confidences route exactly per F9-D04 (0.60, 0.84, 0.85).
4. Review decisions apply only to existing pending items; approving a
   non-recipe ingredient is rejected.
5. After review, coverage counts in the report match stored review states.

## Done checklist

- [ ] Thresholds and retry recorded as Gate 1 constants, not magic numbers
  scattered in code.
- [ ] Pending queue is fully reconstructible from the report alone.
- [ ] Manual labels carry method/run provenance.
- [ ] Focused and full Docker tests pass.

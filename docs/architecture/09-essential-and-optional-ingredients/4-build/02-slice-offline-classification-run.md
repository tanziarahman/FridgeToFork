# Slice 2 — Offline Classification Run

**Risk:** High — this creates catalogue truth; wrong or partial writes would
poison every later match.

**Depends on:** Slice 1 and Gate 1. Uses the fake classifier only.

## Behavior

An operator starts a classification run for a staging snapshot version. The
job shows a dry-run count first, then processes unclassified recipes in
bounded batches: send dish name + canonical ingredient names to the
classifier, receive one label per ingredient, store snapshot-bound
`IngredientRole` rows, and write a coverage report (total / approved /
pending / rejected / cache hits). Re-running resumes by skipping finished
recipes. An interrupted run leaves finished recipes saved and the rest
pending — never half-labelled as approved.

## Files it may touch

Logical boundaries, exact paths frozen at Gate 0:

- Feature 8 `data-prep` batch runner for classification.
- Feature 9 classifier adapter interface + fake implementation; validation
  policy module (full threshold routing lands in Slice 3 — here, accept only
  structurally valid output at the gate's default band).
- Label/run storage under Feature 8's snapshot boundary; report writer to
  `recipe-data/reports/<snapshot-version>/`.
- Unit/integration tests with the fake classifier.

No live provider, review step, or search consumption in this slice.

## Tests — errors first

1. Missing snapshot or empty staging set aborts before any classifier call.
2. Database unavailable aborts before provider calls; staging unchanged.
3. Fake-provider outage mid-run: finished batches persist, remainder stays
   pending, report states the gap.
4. Re-running a completed run makes zero new classifier calls (asserted).
5. A valid fake run stores one label per ingredient per recipe and the
   report counts match the stored rows.

## Done checklist

- [ ] Gate 1 recorded: input/output shape, cache key, storage, report path.
- [ ] Dry-run precedes live/fake calls in every run mode.
- [ ] Per-recipe writes are atomic; resume is idempotent.
- [ ] Report shows coverage counts and run identity.
- [ ] Focused and full Docker tests pass with the fake classifier.

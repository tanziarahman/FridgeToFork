# Slice 5 — Live Provider and Cache Reuse

**Risk:** Medium — real spend and key handling, plus stale-cache reuse across
snapshots.

**Depends on:** Slices 2–3 and Gate 3. This slice is optional demo wiring: the
plan is complete without it.

## Behavior

Wire the real LLM classifier behind the same adapter contract, configured
only in the `data-prep` environment (key + model + prompt version). A dry-run
shows expected call counts before any live call. Identical recipes in a new
snapshot reuse cached labels by cache key — the provider is called only for
new/changed recipes or a bumped classifier version — and stored rows for the
new snapshot reference the original run. Snapshot promotion with partial
coverage remains allowed and honestly reported.

## Files it may touch

- Feature 9 live classifier adapter (data-prep environment only).
- Cache-key/read-write path in the batch runner (Feature 8 storage).
- Configuration example entries (names only, no secrets).
- Integration tests with the fake provider simulating cache hits/misses;
  one manual dry-run check recorded in `5-results/` if a real key is used.

## Tests — errors first

1. Missing/invalid live configuration fails the run before any call and
   prints no secret values.
2. A changed ingredient list, dish name, or classifier version misses the
   cache and reclassifies; an identical recipe hits it.
3. Provider errors after bounded retries leave recipes pending, never
   approved by fallback.
4. App/search environments contain no classifier key (config assertion).
5. New-snapshot run with mostly identical recipes calls the provider only
   for the changed subset (asserted against the fake).

## Done checklist

- [ ] Gate 3 recorded: provider/model/prompt version or "fake retained".
- [ ] Dry-run count precedes every live run.
- [ ] Cache reuse proven by call-count tests.
- [ ] Coverage report from a real or fake run saved under `5-results/`.
- [ ] Full Docker suite passes without any live key.

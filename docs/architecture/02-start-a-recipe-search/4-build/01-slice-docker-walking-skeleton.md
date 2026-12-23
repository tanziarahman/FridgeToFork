# Slice 1 — Reuse Shared Docker Foundation

> **Plan only.** This slice establishes or verifies the shared Feature 1
> runtime. Do not create a second Feature 2 app/database stack.

## Goal

This shared walking skeleton is already implemented and verified under Feature
1 Gate 0. Feature 2 must reuse it; this slice does not recreate or modify the
root runtime.

## Behavior

- `make up` starts the app and shared database through Docker Compose.
- The app exposes a minimal health/readiness result.
- Readiness is not reported while a required database dependency is unavailable.
- `make test` runs one smoke test in an isolated test profile/database.
- If Feature 1's walking skeleton already exists, this slice verifies and
  reuses it; it does not replace the root Docker files.

## Files it may touch

No shared runtime files are expected to change in this completed prerequisite.
Feature 2 behavior and UI files belong to the following slices. Any defect in
the shared foundation requires a separately approved change.

Feature 1 Gate 0 records the approved Python paths, images, port, and test
commands. Feature 2-specific UI, search, and catalogue files are out of scope
here.

## Tests — errors first

1. **Database unavailable:** readiness is unhealthy/not-ready; the app must not
   return a success-shaped readiness result.
2. **Test isolation:** the test profile refuses to target a development or
   production database/volume.
3. **Healthy startup:** with required services healthy, the app health check
   responds successfully and the Docker smoke test passes.

Gate 0 records the focused Docker pytest command and full `make test` command.

## Done checklist

- [x] Gate 0 choices and the shared runtime are recorded.
- [x] Shared Docker files, health checks, and test service exist in Feature 1.
- [x] `make up` and `make test` were verified for the shared foundation.
- [ ] No Feature 2 search behavior or provider is introduced.

## Open items before execution

- Gate 0 is closed; reuse Feature 1's shared foundation.
- Design/plan approval is still required; this document authorizes no code.

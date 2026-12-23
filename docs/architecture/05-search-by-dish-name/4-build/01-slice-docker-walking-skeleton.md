# Slice 1 — Reuse Shared Docker Foundation

> **Plan only.** Establish or verify the shared Feature 1 runtime; do not create
> a second Feature 5 application/database stack.

## Goal

Feature 1's shared walking skeleton is already implemented and verified under
Gate 0. Feature 5 reuses it and must not recreate or modify the root runtime.

## Behavior

- `make up` starts the shared app and database through Docker Compose.
- The app exposes a minimal health/readiness result.
- Readiness is false while a required database dependency is unavailable.
- `make test` runs one smoke test in an isolated test profile/database.
- If Feature 1's walking skeleton already exists, verify and reuse it.

## Files it may touch

No shared runtime files are expected to change in this completed prerequisite.
Feature 5 search, web, and cache files belong to later slices. Any defect in
the shared foundation requires a separately approved change.

Feature 1 Gate 0 records the approved runtime, paths, port, and Docker test
commands. Feature 5 search, web, and cache code is out of scope here.

## Tests — errors first

1. **Database unavailable:** readiness is unhealthy/not-ready; the app must not
   return a success-shaped readiness result.
2. **Test isolation:** the test profile refuses to target development or
   production databases/volumes.
3. **Healthy startup:** with required services healthy, the app health check
   succeeds and the Docker smoke test passes.

## Done checklist

- [x] Gate 0 choices and the shared runtime are recorded.
- [x] Shared Docker files, health checks, and test service exist in Feature 1.
- [x] `make up` and `make test` were verified for the shared foundation.
- [ ] No Feature 5 provider/search behavior is introduced in this slice.

## Open items before execution

- Gate 0 is closed; reuse Feature 1's shared foundation.
- Design/plan approval is required; this slice authorizes no code.

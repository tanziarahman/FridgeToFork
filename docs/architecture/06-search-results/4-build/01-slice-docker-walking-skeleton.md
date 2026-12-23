# Slice 1 — Reuse Shared Docker Foundation

> Feature 1's shared runtime is already implemented and verified under Gate 0.
> Feature 6 reuses it and must not create another application/database stack.

## Goal

This is a completed shared-runtime prerequisite, not new Feature 6 work. The
Feature 6 slices extend the existing app and test profile.

## Behavior

- Reuse `make up`, the existing health/readiness endpoints, and `make test`.
- Do not add root Docker files, a health endpoint, a database, or a test service.

## Files it may touch

No new files are expected for this completed prerequisite. Any correction to
shared runtime files requires a separately approved change and is outside
Feature 6.

## Tests — errors first

1. **Database unavailable:** readiness is unhealthy/not-ready; the app must not
   return a success-shaped readiness result.
2. **Test isolation:** the test profile refuses to target development or
   production databases/volumes.
3. **Healthy startup:** with required services healthy, the app health check
   succeeds and the Docker smoke test passes.

## Done checklist

- [x] Gate 0 choices and shared Docker commands are recorded.
- [x] Shared app/database health checks and isolated test profile exist.
- [x] `make up` and `make test` were verified for the shared foundation.
- [ ] No Feature 6-specific container or persistence is introduced.

## Open items before execution

- Gate 0 and the shared walking skeleton are complete; reuse them.
- Feature 6 design/plan approval is required; this slice authorizes no code.

# Slice 1 — Reuse Shared Docker Foundation

**Risk:** Medium — verifies the shared development/runtime path before
preference state or search behavior is added.

**Depends on:** Closed Gate 0 in the [roadmap](00-roadmap.md). Reuse Feature
1's existing Docker foundation; do not duplicate its Dockerfile, Compose
stack, database service, or test profile.

## Behavior

Feature 1's shared walking skeleton is already implemented and verified.
Feature 3 adds no second health endpoint or runtime; the first behavior slice
uses the approved shared app and test profile.

## Files it may touch

No shared runtime files are expected to change in this completed prerequisite.
Feature 3 behavior files belong to the following slices. Any defect in the
shared foundation requires a separately approved change.

Gate 0 approves the runtime and Docker test commands. Feature-specific paths
are planned in the following behavior slices.

## Tests — errors first

1. Missing required configuration fails startup clearly and does not print
   secret values.
2. An unavailable database makes readiness fail distinctly; it must not report
   a healthy dependency state.
3. With valid configuration and a healthy database, the app health check
   succeeds. This is the required passing application smoke test.
4. A clean Docker build and test profile run without host-only dependencies.

## Done checklist

- [x] Gate 0 runtime and actual Docker/test commands are recorded.
- [x] Shared app/database services have health checks and isolated test data.
- [ ] The Feature 3 module is registered without duplicating the shared app.
- [x] No duplicate root runtime files are required.
- [ ] Focused and full test commands run inside Docker.

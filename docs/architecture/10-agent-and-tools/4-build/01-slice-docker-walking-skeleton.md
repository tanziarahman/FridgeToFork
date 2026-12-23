# Slice 1 — Reuse Shared Runtime

**Risk:** Medium — verifies the shared runtime before agent contracts.

**Depends on:** Closed Gate 0 in the [roadmap](00-roadmap.md). Reuse Feature
1's existing foundation; do not duplicate root Docker files or services.

## Behavior

Feature 1's shared runtime is complete. Feature 10's first behavior slice
registers its contracts in the existing app; it does not add a runtime
walking skeleton or health endpoint.

## Files it may touch

- No shared runtime files are expected to change.
- Feature 10 registry/contract files and focused tests belong to the next
  behavior slice, not this completed runtime prerequisite.

## Tests — errors first

1. Missing required configuration fails startup clearly, without printing
   secrets.
2. An unavailable database makes readiness fail distinctly.
3. With valid config and a healthy database, health succeeds and the empty
   registry loads — the required passing smoke test.
4. A clean Docker build runs the test profile without host-only dependencies
   or live provider keys.

## Done checklist

- [x] Gate 0 and Docker commands are recorded.
- [x] Shared services and isolated test profile are implemented.
- [x] Feature 10 reuses the shared app without another runtime.

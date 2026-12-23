# Slice 1 — Reuse Shared Docker Foundation

**Status:** Complete prerequisite. Feature 1 Gate 0 already established and
verified the shared runtime; Feature 7 adds no separate Docker work.

**Depends on:** Closed Gate 0 in the [roadmap](00-roadmap.md). Reuse Feature
1's existing foundation; do not duplicate root Docker files or services.

## Behavior

The shared runtime has already been implemented and verified. The Feature 7
detail module is introduced by its behavior slice, not by modifying the
shared-health skeleton.

## Files it may touch

- No shared runtime files are expected to change in this completed prerequisite.

## Tests — errors first

1. Missing required configuration fails startup clearly, without printing
   secrets.
2. An unavailable database makes readiness fail distinctly.
3. With valid config and a healthy database, the health check succeeds.
4. A clean Docker build runs the test profile without host-only dependencies.

## Done checklist

- [x] Gate 0 and shared Docker commands are recorded.
- [x] Shared services have health checks and isolated test data.
- [x] No duplicate runtime is required for Feature 7.

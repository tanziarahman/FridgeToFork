# Slice 1 — Docker Walking Skeleton

**Risk:** Medium — verifies the shared runtime before agent contracts.

**Depends on:** Gate 0 in the [roadmap](00-roadmap.md). Reuse Feature 1's
foundation if it exists; do not duplicate root Docker files or services.

## Behavior

A clean checkout starts the minimal shared app and database in Docker,
returns a health result, and passes one smoke test in the shared test
profile. If Feature 1's skeleton exists, verify it and register the empty
Feature 10 tool registry with a smoke test (no tools callable yet).

## Files it may touch

- If no shared skeleton exists: shared root `Dockerfile`, `compose.yaml`,
  `.dockerignore`, `.env.example`, `Makefile`, coordinated with Feature 1.
- Minimal app entry point and health/readiness module (Gate 0 layout).
- Feature 10 registry stub registration only; no dispatch, model, or tools.
- One smoke test under the Gate 0 test layout.

## Tests — errors first

1. Missing required configuration fails startup clearly, without printing
   secrets.
2. An unavailable database makes readiness fail distinctly.
3. With valid config and a healthy database, health succeeds and the empty
   registry loads — the required passing smoke test.
4. A clean Docker build runs the test profile without host-only dependencies
   or live provider keys.

## Done checklist

- [ ] Gate 0 recorded, including actual Docker/test commands.
- [ ] Shared services have health checks and correct startup dependencies.
- [ ] Test data isolated; no provider keys required by the skeleton.
- [ ] Feature 10 stub registered without duplicating the shared app.
- [ ] Focused and full test commands pass inside Docker.

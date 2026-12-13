# Slice 1 — Docker Walking Skeleton

**Risk:** Medium — verifies the shared runtime before detail behaviour.

**Depends on:** Gate 0 in the [roadmap](00-roadmap.md). Reuse Feature 1's
foundation if it exists; do not duplicate root Docker files or services.

## Behavior

A clean checkout starts the minimal shared app and database in Docker, returns
a health result, and passes one smoke test in the shared test profile. If
Feature 1's skeleton already exists, this slice only verifies it and registers
the Feature 7 detail module with a smoke test.

## Files it may touch

- If no shared skeleton exists: shared root `Dockerfile`, `compose.yaml`,
  `.dockerignore`, `.env.example`, `Makefile`, coordinated with Feature 1.
- Minimal app entry point and health/readiness module (Gate 0 layout).
- Feature 7 detail-module registration only; no detail page yet.
- One smoke test under the Gate 0 test layout.

## Tests — errors first

1. Missing required configuration fails startup clearly, without printing
   secrets.
2. An unavailable database makes readiness fail distinctly.
3. With valid config and a healthy database, the health check succeeds.
4. A clean Docker build runs the test profile without host-only dependencies.

## Done checklist

- [ ] Gate 0 recorded, including actual Docker/test commands.
- [ ] Shared services have health checks and correct startup dependencies.
- [ ] Test data isolated from development data.
- [ ] Feature 7 module registered without duplicating the shared app.
- [ ] Focused and full test commands pass inside Docker.

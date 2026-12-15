# Slice 1 — Docker Walking Skeleton

**Risk:** Medium — verifies the shared runtime and `data-prep` entry point
before any classification behaviour.

**Depends on:** Gate 0 in the [roadmap](00-roadmap.md). Reuse Feature 1/8's
foundation if it exists; do not duplicate root Docker files or services.

## Behavior

A clean checkout starts the minimal shared app and database in Docker,
returns a health result, passes one smoke test in the shared test profile,
and exposes the one-shot `data-prep` command (no-op classification entry) in
the same image. If Feature 1/8's skeleton exists, verify it and register the
Feature 9 module with a smoke test.

## Files it may touch

- If no shared skeleton exists: shared root `Dockerfile`, `compose.yaml`,
  `.dockerignore`, `.env.example`, `Makefile`, coordinated with Features 1/8.
- Minimal app entry point, health/readiness, and `data-prep` command stub
  (Gate 0 layout).
- Feature 9 module registration only; no label schema or provider calls.
- One smoke test under the Gate 0 test layout.

## Tests — errors first

1. Missing required configuration fails startup clearly, without printing
   secrets.
2. An unavailable database makes readiness and `data-prep` fail distinctly,
   before any provider configuration is read.
3. With valid config and a healthy database, health succeeds and the
   `data-prep` stub exits cleanly — the required passing smoke test.
4. A clean Docker build runs the test profile without host-only dependencies.

## Done checklist

- [ ] Gate 0 recorded, including actual Docker/test commands.
- [ ] Shared services have health checks and correct startup dependencies.
- [ ] Test data isolated from development/snapshot data.
- [ ] No classifier key exists in the app environment or image defaults.
- [ ] Focused and full test commands pass inside Docker.

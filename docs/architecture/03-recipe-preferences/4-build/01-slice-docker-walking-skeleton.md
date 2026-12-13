# Slice 1 — Docker Walking Skeleton

**Risk:** Medium — verifies the shared development/runtime path before
preference state or search behavior is added.

**Depends on:** Gate 0 in the [roadmap](00-roadmap.md). Reuse Feature 1's Docker
foundation if it exists; do not duplicate its Dockerfile, Compose stack,
database service, or test profile.

## Behavior

A clean checkout starts the minimal shared application and database in Docker,
returns a health result, and passes one application smoke test in the shared
test profile. If Feature 1's skeleton already exists, this slice only verifies
it and adds the smallest Feature 3 module-registration smoke test needed to
prove the preference module can be wired in.

## Files it may touch

- If the shared skeleton does not exist: shared root `Dockerfile`,
  `compose.yaml`, `.dockerignore`, `.env.example`, and `Makefile`, coordinated
  with Feature 1; otherwise verify/reuse them without duplication.
- Minimal application entry point and health/readiness module under the
  source layout selected in Gate 0.
- Feature 3 module registration/wiring only; no preference schema or search
  behavior.
- One smoke-test module under the test layout selected in Gate 0.

Exact application/test filenames and extensions are frozen in Gate 0; do not
invent them before stack selection.

## Tests — errors first

1. Missing required configuration fails startup clearly and does not print
   secret values.
2. An unavailable database makes readiness fail distinctly; it must not report
   a healthy dependency state.
3. With valid configuration and a healthy database, the app health check
   succeeds. This is the required passing application smoke test.
4. A clean Docker build and test profile run without host-only dependencies.

## Done checklist

- [ ] Gate 0 is recorded, including selected stack and actual Docker/test
  commands.
- [ ] Shared app/database services have health checks and correct startup
  dependencies.
- [ ] Test data is isolated from development and recipe data.
- [ ] Secrets and local data are excluded from images.
- [ ] The Feature 3 module is registered without duplicating the shared app.
- [ ] If Feature 1 already supplied the skeleton, no duplicate root runtime
  files were created.
- [ ] Focused and full test commands run inside Docker.

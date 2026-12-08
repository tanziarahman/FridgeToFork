# Slice 1 — Docker Walking Skeleton

**Risk:** Medium — verifies the shared development/runtime path before touching recipe data.

**Depends on:** Gate 0 in [the roadmap](00-roadmap.md). Reuse Feature 1's
Docker foundation if it already exists; do not duplicate its `Dockerfile`,
Compose stack, database service, or Makefile.

## Behavior

A clean checkout starts the minimal shared app and database in Docker, returns
a basic health result, and passes one app-level smoke test in a test
container. If Feature 1's walking skeleton is already implemented, this slice
adds only a tiny Feature 8 module registration/health smoke test to prove the
feature can be wired into it.

## Files it may touch

- If no shared skeleton exists: root `Dockerfile`, `compose.yaml`,
  `.dockerignore`, `.env.example`, and `Makefile`.
- Minimal application entry point and health/readiness module under the
  source layout chosen in Gate 0.
- One smoke-test module under the test layout chosen in Gate 0.
- Feature 8 module registration/wiring only; no recipe tables or provider
  integration in this slice.
- `docs/architecture/08-recipe-data-preparation/README.md` for exact local
  run instructions once the stack is approved.

Exact application/test filenames and extensions are frozen in Gate 0; do not
invent them before stack selection.

## Tests — errors first

1. Missing required configuration fails startup clearly and does not print
   secret values.
2. With valid configuration and a healthy database, the minimal app health
   endpoint responds successfully. This is the one required passing
   application smoke test.
3. Clean Docker build and test target run without host-only dependencies.

## Done checklist

- [ ] Gate 0 is recorded.
- [ ] Shared app/database services have health checks and correct startup
  dependencies.
- [ ] Test data is isolated from any persistent development dataset.
- [ ] Secrets and local data are excluded from images.
- [ ] `make up`/`make test` are defined only after stack selection and succeed
  in Docker.
- [ ] If Feature 1 already supplied the skeleton, no duplicate root runtime
  files were created.

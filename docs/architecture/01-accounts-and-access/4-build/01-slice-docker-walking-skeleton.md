# Slice 1 — Docker Walking Skeleton

**Risk:** Medium — establishes the runtime and test contract for every later
slice.

**Depends on:** Gate 0 in [the roadmap](00-roadmap.md): approve the runtime,
UI/application framework, database engine, test runner, base images, and local
ports.

## Behavior

A clean checkout starts a minimal application and database in Docker, exposes
a basic health result, and runs one application-level smoke test in a test
container. It proves the Docker/test setup before account behavior is added.
There is no sign-up flow or identity provider in this slice.

## Files it may touch

- Create root `Dockerfile` with `base`, `deps`, `dev`, and `test` stages.
- Create root `compose.yaml` with app, database, test profile, health checks,
  private network, and named database volume.
- Create root `.dockerignore`, `.env.example`, and `Makefile`.
- Create the minimal application entry point and health handler under the
  source layout chosen in Gate 0.
- Create one smoke-test module under the test layout chosen in Gate 0.
- Create `docs/architecture/01-accounts-and-access/README.md` with the exact
  local run commands after the stack is selected.

The application and test module filenames/extensions are fixed at Gate 0; do
not invent them before the stack decision.

## Tests — errors first

1. **Configuration failure:** missing required configuration fails startup
   clearly and does not print secret values.
2. **Walking-skeleton smoke test:** with valid configuration and a healthy
   database, the app health check responds successfully. This is the one
   required passing application test for the skeleton.
3. **Docker verification:** a clean image build and the Makefile test target
   run without host-only dependencies.

## Done checklist

- [x] Gate 0 is recorded.
- [x] App, database, and test containers have health checks/dependencies.
- [x] Secrets and local data are excluded from the image.
- [x] Containers run as non-root where supported.
- [x] `make up` starts a healthy stack from a clean checkout.
- [x] `make test` runs the smoke test in Docker.
- [x] The actual commands and ports are documented in the feature README.

## Verification (2026-12-15)

- Host: Windows x86_64, Docker server `linux/x86_64`.
- `make reset && make up` created a fresh volume, initialized the dev and
  test databases, and reported `app` and `db` healthy.
- `GET /health/live` and `GET /health/ready` returned `200 {"status":"ok"}`.
- `make test` ran in the test container: `5 passed`.
- Both images run as uid `10001(app)`, and the built image excludes `.env`.
- GNU Make 4.4.1 was installed via winget to run the Makefile targets on the
  Windows host; raw `docker compose` equivalents also pass.

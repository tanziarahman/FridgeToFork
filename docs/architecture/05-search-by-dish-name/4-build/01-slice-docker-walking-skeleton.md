# Slice 1 — Shared Docker Walking Skeleton

> **Plan only.** Establish or verify the shared Feature 1 runtime; do not create
> a second Feature 5 application/database stack.

## Goal

Prove the selected project stack starts the shared application in Docker,
reports readiness honestly, and passes one smoke test.

## Behavior

- `make up` starts the shared app and database through Docker Compose.
- The app exposes a minimal health/readiness result.
- Readiness is false while a required database dependency is unavailable.
- `make test` runs one smoke test in an isolated test profile/database.
- If Feature 1's walking skeleton already exists, verify and reuse it.

## Files it may touch

Shared Feature 1 foundation only:

- Root `Dockerfile`, `compose.yaml`, `.dockerignore`, `.env.example`, and
  `Makefile`.
- Smallest stack-specific app entry/health endpoint under the application
  source root.
- One smoke test under the test root and a test service/profile in Compose.
- Minimal shared setup/run instructions.

Exact source/test filenames, image tags, ports, and test command are selected
at Gate 0. Feature 5 search, web, and cache code is out of scope.

## Tests — errors first

1. **Database unavailable:** readiness is unhealthy/not-ready; the app must not
   return a success-shaped readiness result.
2. **Test isolation:** the test profile refuses to target development or
   production databases/volumes.
3. **Healthy startup:** with required services healthy, the app health check
   succeeds and the Docker smoke test passes.

## Done checklist

- [ ] Gate 0 choices and exact paths/commands are recorded.
- [ ] Shared Docker files are created once or verified/reused from Feature 1.
- [ ] App/database health checks distinguish readiness from liveness.
- [ ] Tests use disposable data.
- [ ] Failure tests fail for the intended reason before implementation.
- [ ] `make up` and `make test` work from a clean checkout in Docker.
- [ ] No Feature 5 provider/search behavior is introduced in this slice.

## Open items before execution

- Close Gate 0 and verify whether Feature 1's shared walking skeleton exists.
- Design/plan approval is required; this slice authorizes no code.

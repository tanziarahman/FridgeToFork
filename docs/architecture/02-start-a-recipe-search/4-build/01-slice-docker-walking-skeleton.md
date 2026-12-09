# Slice 1 — Shared Docker Walking Skeleton

> **Plan only.** This slice establishes or verifies the shared Feature 1
> runtime. Do not create a second Feature 2 app/database stack.

## Goal

Prove that the selected project stack can start the shared application in
Docker, report readiness honestly, and pass one smoke test.

## Behavior

- `make up` starts the app and shared database through Docker Compose.
- The app exposes a minimal health/readiness result.
- Readiness is not reported while a required database dependency is unavailable.
- `make test` runs one smoke test in an isolated test profile/database.
- If Feature 1's walking skeleton already exists, this slice verifies and
  reuses it; it does not replace the root Docker files.

## Files it may touch

Shared Feature 1 foundation only:

- Create/modify root `Dockerfile`, `compose.yaml`, `.dockerignore`,
  `.env.example`, and `Makefile`.
- Add the smallest stack-specific app entry/health endpoint under the
  application source root.
- Add one smoke test under the test root and a test service/profile in Compose.
- Add only the minimum setup/run instructions needed for the shared skeleton.

Exact source/test filenames, image tags, ports, and test command are selected at
Gate 0. Feature 2-specific UI, search, and catalog files are out of scope here.

## Tests — errors first

1. **Database unavailable:** readiness is unhealthy/not-ready; the app must not
   return a success-shaped readiness result.
2. **Test isolation:** the test profile refuses to target a development or
   production database/volume.
3. **Healthy startup:** with required services healthy, the app health check
   responds successfully and the Docker smoke test passes.

The exact test names and commands are frozen at Gate 0.

## Done checklist

- [ ] Gate 0 choices and exact paths/commands are recorded.
- [ ] Shared Docker files are created once or verified/reused from Feature 1.
- [ ] App and database health checks distinguish readiness from liveness.
- [ ] The test service uses disposable test data.
- [ ] Error tests fail for the intended reason before implementation.
- [ ] `make up` and `make test` work from a clean checkout in Docker.
- [ ] No Feature 2 search behavior or provider is introduced.

## Open items before execution

- Close Gate 0: stack, images, ports, exact health path, focused test command,
  and whether Feature 1's shared skeleton already exists.
- Design/plan approval is still required; this document authorizes no code.

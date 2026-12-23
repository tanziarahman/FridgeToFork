# Slice 1 — Register `data-prep` in Shared Runtime

**Risk:** Low-medium — wires the Feature 9 batch entry point into the shared
runtime without duplicating infrastructure.

**Depends on:** Closed Gate 0 in the [roadmap](00-roadmap.md). Feature 1's
shared runtime exists; reuse it and Feature 8's `data-prep` process.

## Behavior

Register the one-shot Feature 9 classification entry in Feature 8's shared
`data-prep` process. Do not add a new app/database, health endpoint, container,
or root Docker file.

## Files it may touch

- Feature 8 `data-prep` entry point and Feature 9 registration only.
- Feature 9 module registration only; no label schema or provider calls.
- Focused test in the existing test layout.

## Tests — errors first

1. Missing required configuration fails startup clearly, without printing
   secrets.
2. An unavailable database makes readiness and `data-prep` fail distinctly,
   before any provider configuration is read.
3. With valid config and a healthy database, health succeeds and the
   `data-prep` stub exits cleanly — the required passing smoke test.
4. A clean Docker build runs the test profile without host-only dependencies.

## Done checklist

- [x] Gate 0 runtime and Docker test commands are recorded.
- [x] Shared services have health checks and an isolated test profile.
- [ ] No classifier key exists in the app environment or image defaults.
- [ ] Focused Docker test for the new entry point passes.

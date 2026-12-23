# Slice 1 — Add Feature 8 Package to Shared App

**Risk:** Low — establish the Feature 8 package boundary in the existing
Python app without adding runtime infrastructure.

**Depends on:** Closed Gate 0 in [the roadmap](00-roadmap.md). Feature 1's
Docker foundation exists and is the only shared app/database/test stack.

## Behavior

Feature 8 has an importable package under the shared application source root.
Importing it requires no provider credentials and has no data or network side
effects. The existing Docker health/test commands continue to pass.

## Files it may touch

- `src/fridge_to_fork/recipe_data/__init__.py`
- `tests/recipe_data/test_package.py`
- No changes to root `Dockerfile`, `compose.yaml`, Makefile, or shared health
  endpoints unless an independently approved correction is required.

Use the approved Python 3.12/FastAPI layout and existing Docker test profile.

## Tests — errors first

1. Feature 8 imports without requiring provider credentials or mutating data.
2. Existing app liveness/readiness behavior remains unchanged.
3. Existing Docker test profile runs with the isolated test database.

## Done checklist

- [x] Gate 0 is reused; no Feature 8 runtime is introduced.
- [x] Feature 8 package imports without provider credentials or side effects.
- [x] `make test` succeeds in Docker without live providers.

# Gate 0 — Runtime and Test Foundation Decision

**Status:** Approved by the owner before Phase 5 implementation.

**Date:** 2026-12-15

## Decision

- Language/runtime: Python 3.12, base image `python:3.12-slim`.
- Application framework: FastAPI with Uvicorn (`fridge_to_fork.main:app`).
- Database engine: PostgreSQL 16, image `postgres:16-alpine`.
- Test runner: pytest with the FastAPI/Starlette test client.
- Local port: `127.0.0.1:8000` mapped to container port `8000`.
- Source root: `src/fridge_to_fork/`.
- Test root: `tests/`.
- Health paths: `/health/live` (liveness) and `/health/ready` (DB-backed
  readiness).
- Make entry points: `make up` and `make test`.
- Focused test command:
  `docker compose --profile test run --rm test tests/test_health.py::test_liveness_and_readiness_succeed_with_healthy_database`.

## Consequences

- The UI framework remains a later choice; this skeleton uses FastAPI as the
  single application entry point.
- Later slices reuse the root Dockerfile, Compose stack, Makefile, and test
  profile rather than creating another app/database stack.
- Exact local commands and configuration are documented in the feature
  [README](../README.md).

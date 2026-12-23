# Search by Ingredients — Design

**Status:** Owner-approved for implementation on 2026-12-23. The design and
build roadmap are approved; implementation remains gated on cross-feature
contracts.

## Read in order

1. [Options and decision](01-options-and-decision.md)
2. [Vision and goals](02-vision-and-goals.md)
3. [System architecture](03-system-architecture.md)
4. [Domain model](04-domain-model.md)
5. [Workflow](05-workflow.md)
6. [Guardrails and reliability](06-guardrails-and-reliability.md)
7. [Testing strategy](07-testing-strategy.md)
8. [Shared Docker runtime](08-docker-runtime.md)
9. [Open decisions](09-open-decisions.md)
10. [Owner decisions](../3-decisions/01-owner-decisions.md)
11. [Build roadmap and slices](../4-build/00-roadmap.md)

## Responsibility split

- **Feature 8** owns prepared recipe data, canonical ingredient resolution,
  ingredient roles, cuisine options, snapshot versions, and application of
  strict/soft preference rules to authoritative recipe data.
- **Feature 4** compares the user's recognized ingredients with Feature 8's
  prepared recipe roles, ranks full and partial matches, and returns missing
  required-ingredient details.
- **Feature 6** presents the returned candidates. Feature 4 does not render
  result cards or perform web fallback.

The shared runtime foundation (Python 3.12, FastAPI/Uvicorn, PostgreSQL 16,
pytest, Docker Compose) is approved under Feature 1 Gate 0. The UI framework
and external providers remain open. No application code or tests are
authorized until the required cross-feature contracts are closed.

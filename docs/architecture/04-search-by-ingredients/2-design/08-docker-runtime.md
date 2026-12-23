# Docker Runtime

Feature 4 adds no Docker service. It reuses the owner-approved Feature 1
foundation:

| Runtime | Feature 4 use |
|---|---|
| Python 3.12 / FastAPI / Uvicorn app | Hosts the Feature 4 in-process search module |
| PostgreSQL 16 | Shared Feature 8 catalogue and application data; Feature 4 adds no tables by default |
| pytest test profile | Unit and integration tests with isolated test database and faked boundaries |
| Docker Compose | Existing shared app/database/test services and commands |

Gate 0 approved these runtime choices on 2026-12-15. Reuse the root
`Dockerfile`, `compose.yaml`, Makefile, and test profile. The UI framework and
external providers remain open project decisions, but Feature 4 adds no
provider.

Feature 8 owns persistent recipe/role data. Feature 4 is an application module
and introduces no volume, cache, queue, worker, or separate database.

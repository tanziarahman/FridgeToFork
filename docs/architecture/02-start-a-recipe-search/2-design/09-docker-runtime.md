# Docker Runtime and Container Plan

This feature reuses the project runtime. It does not add a separate application,
database, search service, worker, cache, or LLM container. Exact images, ports,
and environment names remain unknown until the stack is approved.

| Logical container/runtime | Responsibility | Feature 2 change | Dependencies |
|---|---|---|---|
| `app` — shared application container | Hosts the modular monolith: UI boundary, Feature 1 orchestrator, conversation module, and recipe-search modules | Add the path UI/request contract inside the existing app; no new service | Shared database; required sign-in through the selected identity provider |
| `db` — shared application database | Stores existing conversation/message records and recipe catalogue data | Reuse existing service; no Feature 2 database | App health/readiness checks |
| `test` — test profile/container | Runs unit, contract, component, and integration tests | Add focused Feature 2 tests to the established test image/profile | Disposable test database/schema; test doubles |
| User browser — not a container | Runs the UI and holds unsent form draft state | No Docker service | App endpoint |
| Managed identity provider — external | Identity/session verification for required sign-in | No new local container; fake or approved sandbox for tests | Provider choice remains open |

## Runtime contract to settle with the stack

- Image names/tags and supported CPU architecture.
- Whether UI assets are served by `app` or another existing runtime role.
- App and database ports; no port is assumed here.
- Environment variables and secret injection for identity configuration.
- Health checks that distinguish app liveness from database/catalog readiness.
- Isolated test database/schema and volumes that cannot mutate development or
  production data.
- Docker Compose test profile and exact focused/full test commands.

Follow the project's Docker-first Build Playbook after the stack and owner
approval gates are closed. Do not create Dockerfiles or Compose configuration
as part of this design task.

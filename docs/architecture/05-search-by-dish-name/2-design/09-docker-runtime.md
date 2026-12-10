# Docker Runtime and Container Plan

Feature 5 reuses the project runtime. It does not add a separate dish-search
service, database, worker, queue, or cache. Exact images, ports, and environment
variables remain open until the stack is selected.

| Logical container/runtime | Responsibility | Feature 5 change | Dependencies |
|---|---|---|---|
| `app` — shared application container | Feature 1 UI/orchestration/web tools plus Feature 8 catalogue and web-recipe modules | Add the typed dish-search flow inside the existing app; no new service | Shared database, identity provider, approved web provider |
| `db` — shared application database | Local catalogue, conversation records, and permitted web-recipe cache records | Reuse existing service; no Feature 5 database | App health/readiness |
| `test` — test profile/container | Runs unit, contract, integration, and browser tests | Add focused Feature 5 tests to existing test image/profile | Disposable test database and fake providers |
| User browser — not a container | Runs the UI and displays local/web candidates | No Docker service | App endpoint |
| Managed identity provider — external | Required sign-in/session verification under Feature 1 | No local Feature 5 container | Provider selection remains open |
| Web search/extraction provider — external | Finds and extracts recipe pages after local search has no plausible result | No local provider container | Provider, terms, quotas, and credentials remain open |

## Runtime contract to settle with the stack

- Reuse Feature 1's approved Docker images, Compose services, ports, and
  environment conventions.
- Keep provider credentials in approved secret configuration, never in images,
  browser state, logs, or committed files.
- Use fake web providers and a disposable database in routine tests.
- Preserve separate app liveness and database/catalogue readiness checks.
- Define the Docker test profile and exact focused/full test commands at Gate 0.

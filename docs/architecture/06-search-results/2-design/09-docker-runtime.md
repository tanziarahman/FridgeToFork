# Docker Runtime and Container Plan

Feature 6 reuses the existing Feature 1 runtime; it adds no independent
application, result database, cache, worker, or service. Exact image tags,
shared ports, environment variables, and volumes are approved by Feature 1
Gate 0; UI-specific configuration remains open.

| Runtime/container | Responsibility | Feature 6 change | Ports/env/volumes |
|---|---|---|---|
| `app` — shared application | Feature 1 orchestrator/UI plus Feature 6 result presentation and existing Feature 4/5/7 modules | Extend existing app; no new container | Inherit Feature 1 Gate 0 runtime values |
| `db` — shared application database | Catalog, conversations, and permitted web-cache data owned by Features 1/8 | Reuse existing service; no Feature 6 result table | Inherit Feature 1/8 contract; no new volume |
| `test` — test profile/container | Focused/full tests against disposable data and fake candidate/detail boundaries | Reuse existing test image/profile | Disposable test database/schema only |
| User browser — not a container | Displays result sections/cards and handles transient view state | No Docker service | Connects to the existing app endpoint |
| Managed identity provider — external | Authentication/session handled by Feature 1 | No Feature 6 service | Provider configured by Feature 1 |

No separate cache, queue, result API, worker, or third-party provider is
required by Feature 6. Future web-provider calls remain owned by Feature 5.

## Runtime requirements to inherit

- Feature 1's health/readiness checks and shared Compose network.
- No Feature 6-owned secret or provider environment variable.
- Test profile must use isolated disposable data.
- Exact ports, images, environment variables, volumes, and Docker commands
  follow the stack decision; do not invent them here.

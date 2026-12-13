# Docker Runtime and Container Plan

This is a logical runtime plan, not a Compose file. Feature 7 reuses Feature
1's shared modular-monolith runtime and adds no container.

| Runtime | Role in Feature 7 | Change |
|---|---|---|
| `app` — shared application container | Hosts Feature 1 UI/orchestration and the Feature 7 detail flow with existing Feature 8 modules | Extend existing app; no new service |
| `db` — shared application database | Existing catalog, conversation, and permitted web-cache data owned by Features 1/8 | Reuse existing service; Feature 7 adds no table |
| `test` — shared test profile | Runs Feature 7 tests against a disposable database with fake identity/catalogue/web boundaries | Reuse existing profile; not a Feature 7 service |
| User browser — not a container | Displays the detail page | No Docker service |
| Managed identity / web tools — external | Authentication (Feature 1) and related-content providers | No Feature 7 container |

Ports, images, environment variables, and volumes follow Feature 1's selected
contract. No cache, worker, queue, or provider credential is added by
Feature 7; related-content providers, if wired live for the demo, are
configured through Feature 1's existing web-tool settings and faked in tests.

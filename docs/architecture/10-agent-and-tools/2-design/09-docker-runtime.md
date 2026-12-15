# Docker Runtime and Container Plan

This is a logical runtime plan, not a Compose file. Feature 10 adds no
container, service, or framework runtime; it lives inside Feature 1's shared
application.

| Runtime | Role in Feature 10 | Change |
|---|---|---|
| `app` — shared application container | Orchestrator, tool registry/dispatch, model adapter (fake by default) | Extend existing app; LLM/web keys only here, server-side, via Feature 1 settings |
| `db` — shared application database | Conversations/messages and existing catalogue/cache data | Reuse existing service; no Feature 10 table |
| `test` — shared test profile | Contract/component tests with fake LLM and fake tools | Reuse existing profile; not a Feature 10 service |
| User browser — not a container | Chat/results UI | No Docker service |
| LLM / web providers — external | Optional live demo wiring | No Feature 10 container; faked in tests |

Ports, images, environment names, and volumes follow Feature 1's selected
contract. No agent framework, vector store, queue, or cache container is
introduced.

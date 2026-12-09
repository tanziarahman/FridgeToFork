# System Architecture

## Scope and constraints

Feature 2 implements the user-facing search-start flow and typed handoff only.
It extends Feature 1's modular monolith and calls Feature 8's recipe-search
modules through an application-owned boundary. The UI framework, language,
database engine, test runner, ports, and exact module interface are not selected.

## Logical components

- **Recipe Agent UI:** path selection/confirmation, path-specific form,
  client-side validation, busy state, and retry display.
- **Feature 1 application orchestrator (existing):** verifies the required
  signed-in session, validates the typed request, coordinates the selected
  path, and owns any conversation writes. Feature 2 does not introduce another
  orchestration owner.
- **Conversation module (existing):** owns account-scoped conversation and
  message persistence. Whether a submitted search is recorded, and its
  transaction ordering relative to search handoff, remain open decisions; see
  [open decisions](10-open-decisions.md).
- **Recipe catalog/search modules (Feature 8):** receive the typed intent and
  perform the matching in their own feature scope. They are logical modules in
  the same application, not network services.
- **Application data store (existing):** holds existing conversation/catalog
  records. Feature 2 does not add a separate search database.
- **Managed identity service (existing Feature 1 boundary):** used only as
  part of the existing sign-in flow. Feature 1 requires an account for recipe
  searches; provider selection remains open.

## Component view

```mermaid
flowchart LR
    U[User] -->|selects path, confirms, enters input, submits| UI[Recipe Agent UI]
    UI -->|requests cuisine options and snapshot version for Ingredients path| H
    H -->|loads supported cuisines| S[Feature 8 recipe-search modules]
    S -->|reads active snapshot cuisine counts| DB[(Shared application data store)]
    S -->|returns options and snapshot version| H
    H -->|returns options and snapshot version| UI
    UI -->|sends typed path request and idempotency key| H[Feature 1 application orchestrator]
    H -->|validates the required signed-in session| ID[Feature 1 identity adapter]
    H -->|dispatches validated path and fields| S[Feature 8 recipe-search modules]
    H -->|stores submitted turn only under approved conversation policy| C[Feature 1 conversation module]
    C -->|persists conversation/message data| DB[(Shared application data store)]
    S -->|reads active catalog and approved data| DB
    H -->|returns accepted status or a bounded error| UI
```

Arrows are logical calls/data flow; the orchestrator, conversation module, and
recipe-search modules remain within the existing application deployment.

## Runtime/container view

Feature 2 adds no independently deployed component:

1. **Application container:** existing modular monolith; hosts the UI boundary,
   Feature 1 orchestrator, conversation module, and recipe-search modules. Exact UI hosting
   depends on the selected stack.
2. **Application database container:** existing shared database service for
   conversations and catalog data. No Feature 2 database is introduced.
3. **Test container/profile:** runs focused and full tests against an isolated,
   disposable test database/schema.
4. **User browser:** client runtime, not a Docker container.
5. **Managed identity provider:** external service used by the required
   sign-in flow; provider selection remains open and no local Compose service
   is added by this feature.

Exact images, ports, environment variables, health checks, and volumes are
deferred until the project stack and Feature 1 runtime are approved. See
[Docker runtime](09-docker-runtime.md).

## Trust boundaries

- Treat all submitted text and cuisine values as untrusted input.
- Derive account/conversation ownership from the verified application session;
  never trust an owner identifier supplied in the request body.
- Sign-in is required for recipe searches, as specified by Feature 1's approved
  guardrails.
- For a selected cuisine, bind the option list to its catalogue snapshot
  version. Reject a stale selection with a refreshable error rather than
  silently searching a different catalogue.
- Pass the selected path as an explicit enum/field. Do not ask an LLM to infer
  it.
- The recipe-search module remains authoritative for catalogue matching. The
  UI does not fabricate or rank results.

## Feature boundary

Feature 2 ends at the typed handoff; result rendering and no-match behavior are
covered by later feature designs. The UI shows progress immediately before
sending and clears it only on a terminal response. The exact meaning of a
terminal acknowledgement (accepted versus completed) must match the Feature 8
contract. A downstream failure must be reported as a failed submission, not as
an empty successful result.

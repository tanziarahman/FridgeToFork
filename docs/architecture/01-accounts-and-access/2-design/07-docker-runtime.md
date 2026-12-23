# Accounts and Access — Docker Runtime and Container Plan

This is a logical local-development plan, not a Compose file. Feature 1 Gate 0
approved Python 3.12, FastAPI/Uvicorn, PostgreSQL 16, pytest, and the shared
Docker foundation. UI and external-provider settings remain open.

## Proposed local containers

| Container/service | Responsibility | Ports | Environment/configuration | Dependencies | Volumes |
|---|---|---|---|---|---|
| `app` | UI and modular application backend in one deployable unit; serves account, chat, recipe, export, and deletion flows. Also runs the one-off recipe import command. | Proposed local HTTP port `8000`; bind to loopback for local development. Final port depends on the selected UI/runtime. | `APP_ENV`, `APP_PORT`, `DATABASE_URL`, `AUTH_ISSUER_URL`, `AUTH_AUDIENCE`, `AUTH_CLIENT_ID`, optional provider-specific server credential, `LLM_API_KEY`, `LLM_MODEL`, `WEB_SEARCH_API_KEY`, `VIDEO_API_KEY`, `NUTRITION_API_KEY`, `SMTP_HOST`, `SMTP_PORT`, `EMAIL_FROM`. Provider-specific names are placeholders; secrets stay in ignored local `.env` or a secret manager. | Healthy database; managed identity, LLM, web, video, nutrition, and email services are outbound dependencies as configured. | Development source bind mount; optional read-only recipe source mount for import. No chat data stored in the container filesystem. |
| `db` | Persistent application data: recipe catalog, account mapping, conversations, messages, and derived recipe classifications. | PostgreSQL 16; internal `5432`; host access only for local developer tooling. | Shared DB configuration from the approved Compose setup. | None. Must provide a health check before `app` starts. | Shared named volume from Feature 1 Gate 0. |
| `test` | One-off/profile-based test runner built from the same application image, using isolated test configuration and data. | No published port unless a future test tool requires one. | `APP_ENV=test`, isolated `DATABASE_URL`, provider sandbox or test-double settings, test-only secrets if needed. Never use production credentials. | Test database healthy; optional local mail capture or identity-provider sandbox. | Prefer ephemeral test data; never share production data volumes. |
| `mail-capture` (optional dev/test profile) | Captures OTP and password-reset emails locally when the identity/email setup supports a custom SMTP sink. | Proposed SMTP `1025`; browser inbox `8025`. | SMTP host/port and UI settings only; no production email credentials. Exact container/tool is undecided. | None; app or identity sandbox points to it when supported. | Usually none; retain only if test investigation requires it. |

## External services (not local Docker containers)

| Service | Responsibility | Network | Configuration | Local volume |
|---|---|---|---|---|
| Managed identity | Passwords, registration OTP, reset links, and sessions. | Outbound TLS, typically `443`; provider-hosted. | Issuer/tenant, audience/client ID, redirect URLs, and server credentials only if required. | Not applicable. |
| LLM provider | Request interpretation and response generation; optional one-time essential/optional classification helper. | Outbound TLS, typically `443`. | API key, selected model, timeout and policy configuration. | Not applicable. |
| Web/video/nutrition providers | Search, web recipe extraction, related content, and recipe-data enrichment. | Outbound TLS, typically `443`. | Provider keys, quotas, and source configuration. | Not applicable. |
| Email delivery | Registration OTP and password-reset link delivery. May be managed by identity provider or configured SMTP. | Outbound TLS, typically `443` or provider SMTP port. | Sender identity and provider-specific credentials. | Not applicable. |

All external products and their data-retention terms remain undecided. Do not
send production user content to a test/sandbox configuration.

## Network and persistence rules

- Compose services communicate by service name on a private project network;
  containers do not use `localhost` to reach one another.
- Publish only the application port for ordinary local use. Keep the database
  port internal unless a developer explicitly needs local database tooling.
- Use named volumes for persistent database state, not container writable
  layers.
- Mount the source dataset read-only for a local import job. Confirm dataset
  licensing and provenance before distributing it or baking it into an image.
- Do not place `.env`, provider credentials, or user chat content in images.
- Use health checks and wait for the database health check before app/test
  startup.
- Run app and test containers as non-root with pinned base-image versions once
  the language/runtime is selected.

## Not included in the initial runtime

- **No generic queue or worker in the Feature 1 base runtime.** Feature 8's
  separately planned nutrition-enrichment worker is a feature-specific
  addition; Feature 9 classification runs in the one-shot `data-prep` process.
- **No cache container by default.** Add one only for a defined cache use case
  and invalidation policy.
- **No local identity container by default.** Use a provider sandbox or
  isolated test double; do not assume production identity credentials in
  Docker.

Feature-specific plans must reuse the approved shared ports and runtime values;
provider-specific environment names remain open until providers are selected.

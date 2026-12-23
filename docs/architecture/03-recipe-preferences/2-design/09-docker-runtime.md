# Docker Runtime and Container Plan

This is a logical runtime plan, not a Compose file. Feature 3 reuses Feature 1's
shared modular-monolith runtime. The application stack, database engine, final
port values, environment-variable names, and test commands are not selected.

## Containers

| Service | Feature 3 responsibility | Ports | Environment/configuration | Volumes |
|---|---|---|---|---|
| `app` | Hosts the Feature 1 UI/orchestrator and Feature 3 preference policy with the existing search/data modules. | Reuse Feature 1's local application port; current shared Feature 8 draft proposes loopback HTTP `8000`, not an approved value. | Existing `APP_ENV`, application port, `DATABASE_URL`, and Feature 1 identity configuration. No Feature 3 secret or provider key. | Existing development source bind mount only; no new Feature 3 volume. |
| `db` | Stores conversation-owned preference state through Feature 1's existing persistence boundary. | Internal database port follows the selected engine; do not publish publicly. | Existing database name/user/password and connection configuration; exact names follow stack selection. | Reuse Feature 1's named application-data volume; no Feature 3-specific volume. |
Feature 3 tests run through Feature 1's existing test profile against a
disposable test database/schema with fake identity/search/catalogue providers.
That profile must reject a non-test database target; it is not a new
Feature 3 container or service.

## Not required by Feature 3

- No `cache` or Redis container: preference state is persisted in the existing
  application database; no cache is justified.
- No `worker` container: preference validation and ranking context are
  synchronous application work; Feature 3 creates no background job.
- No separate API or preference service.
- No LLM, web, or nutrition provider credential. Feature 3 does not call
  external providers.

## External dependencies

The managed identity provider remains external and is used only through
Feature 1's authenticated boundary. No new outbound network dependency is
introduced.

## Runtime safeguards

- Reuse Feature 1's private Compose network and health checks.
- Keep the database internal and mount persistent data only through the
  existing named volume.
- Do not expose credentials to the browser or bake them into images.
- Use an isolated disposable test database/schema and fake providers.
- Reuse Gate 0's approved port, images, shared environment, and volumes.
  Provider-specific environment names remain open until providers are selected.

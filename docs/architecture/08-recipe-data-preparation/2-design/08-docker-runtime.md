# Docker Runtime and Container Plan

This is a logical local-development plan, not a Compose file. The project
stack, database engine, and external providers are not selected, so the ports
and environment names below are proposed contracts, not approved values.
Follow the Build Playbook: app and tests run in Docker, secrets stay outside
images, and persistent data uses named volumes.

## Proposed local containers

| Service | Responsibility | Ports | Environment/configuration | Dependencies | Volumes |
|---|---|---|---|---|---|
| `app` | Recipe Agent UI/API and modular search/data modules. Handles prompt intent, local search, nutrition quality gating, and web fallback. It does not call USDA synchronously for ordinary searches. | Proposed HTTP `8000` on loopback; final port follows the selected UI/runtime. | `APP_ENV`, `APP_PORT`, `DATABASE_URL`, Feature 1 auth issuer/audience settings, selected web-search credentials. No USDA secret in the UI container. | Healthy `db`; managed identity and web provider are external dependencies as configured. | Dev source bind mount only; no runtime recipe-data files writable in the container. |
| `db` | Relational application data, active/staging recipe snapshots, ingredient/nutrition provenance, classifications, and enrichment jobs. Database engine is open. | If PostgreSQL is selected: internal `5432`; publish to host only for local developer tooling. | Conceptual `DB_NAME`, `DB_USER`, `DB_PASSWORD`; exact names follow the selected engine. | None; must expose a health check. | Named volume such as `recipe-agent-data`. |
| `data-prep` | One-shot import, normalization, calculation, and quality-report job using the same application image. Ordinary import uses approved local/cache inputs; an explicit refresh mode may call USDA. | No inbound port. | `APP_ENV=prepare`, `DATA_PREP_MODE=import|refresh`, `DATABASE_URL`, `SOURCE_DATA_PATH`, `DATASET_VERSION`, `REPORT_DIR`; `FDC_API_KEY` and `USDA_MIN_INTERVAL_SECONDS` only for explicit refresh. Optional classification-provider secret only if selected. | Healthy `db`; outbound USDA/classifier APIs only in the explicitly enabled mode. | Source mounted read-only; reports written to `recipe-data/reports/<snapshot-version>/` via host-visible bind mount; staging records go to DB. |
| `nutrition-worker` | Claims ingredient-scoped durable enrichment jobs, rate-limits USDA lookups, writes versioned overlays/provenance, and updates future search eligibility. Same codebase/image as app; separate process added by Feature 8. | No inbound port. | `APP_ENV=worker`, `DATABASE_URL`, `FDC_API_KEY`, `USDA_MIN_INTERVAL_SECONDS`, bounded retry/concurrency settings. | Healthy `db`; outbound USDA API; uses shared DB-backed quota coordination with `data-prep`. | No local durable state; jobs/results are in DB. |
| `test` | One-shot unit/integration/contract tests using fake providers and an isolated disposable test database/schema. | No published port by default. | `APP_ENV=test`, a test-only `DATABASE_URL`/schema, fake USDA/web provider settings. Startup must reject a non-test database target. No production API keys. | Healthy `db`; no live USDA dependency. | No persistent test data; never use the active development database/schema or its recipe volume. |

## External services (not Docker containers)

| Service | Responsibility | Network/configuration | Volume |
|---|---|---|---|
| USDA FoodData Central | Per-ingredient nutrient lookup for batch preparation and approved missing-data enrichment. | Outbound TLS, typically port `443`; inject `FDC_API_KEY` only into prep/worker environments; enforce current provider quotas. | None locally; persist only required lookup results and provenance. |
| Web search/recipe extraction | Find and extract recipes when no plausible/reliable local candidate exists. | Outbound TLS, typically port `443`; provider and API key are open. | Web recipe cache in the application DB only when reuse terms permit. |
| Optional classification provider (not committed) | One-time main/optional classification helper only if the owner selects a model-based method; manual/rules-assisted review remains possible. | Outbound TLS, typically port `443`; provider/model/retention policy open. | Send recipe ingredient data only; store classification, confidence, and provenance—not chat prompts or provider secrets. |
| LLM response provider | Interpret free-form requests and phrase explanations under Feature 1; never perform authoritative ranking. | Outbound TLS, typically port `443`; provider/model and retention policy open. | `LLM_API_KEY`, `LLM_MODEL`; provider-specific configuration. No local volume. |
| Managed identity | Account/session validation from Feature 1. | Provider-hosted; outbound TLS, typically port `443`. | Not applicable. |

## Network and storage rules

- Use a private Compose network; containers reach one another by service name.
- Keep the database port internal by default; expose only the app port to the
  local host.
- Mount the source dataset read-only for `data-prep`. Verify source
  redistribution terms before distributing the dataset or baking it into an
  image.
- Use a named DB volume for durable snapshots, job state, and caches; do not
  store them in a container writable layer.
- Do not mount `.env` into the frontend or expose API keys to browsers.
- Use Docker health checks and wait for DB health before app, prep, worker, or
  test operations. The test service must connect to a distinct disposable
  database/schema inside the shared DB service and fail closed if configured
  with the active development database.
- No Redis/queue container is proposed initially; a database-backed job table
  keeps this modular-monolith deployment smaller. Revisit only if measured
  worker throughput requires it.
- The test profile must use fake/sandbox services; it must not use production
  USDA or web credentials.
- Reuse Feature 1's app, database, and test profile. Feature 8 adds one-shot
  `data-prep` and `nutrition-worker` processes using the same application
  image; it does not add another app, database, queue, or cache service.

Exact image versions, build stages, port values, and environment-variable
names are finalized only after stack/provider decisions.

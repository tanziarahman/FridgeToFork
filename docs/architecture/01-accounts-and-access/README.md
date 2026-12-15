# Accounts and Access — Runtime Foundation

This feature owns the shared local runtime used by every later slice. Gate 0
(runtime and test foundation) was approved by the owner before this skeleton
was created.

## Approved stack

| Concern | Choice |
|---|---|
| Language/runtime | Python 3.12 (`python:3.12-slim`) |
| Application framework | FastAPI with Uvicorn |
| Database | PostgreSQL 16 (`postgres:16-alpine`) |
| Test runner | pytest (with FastAPI/Starlette test client) |
| Local app port | `127.0.0.1:8000` (loopback only) |
| Source layout | `src/fridge_to_fork/` |
| Test layout | `tests/` |
| Compose database volume | named volume `pgdata` |

The UI framework (for example Streamlit/Gradio) is not part of this
walking-skeleton slice and remains a follow-up stack choice. The FastAPI app
is the single application entry point for now.

## Local run commands

From a fresh checkout:

```sh
cp .env.example .env
make up
make logs
make test
```

On Windows PowerShell, copy the environment file with
`Copy-Item .env.example .env`. The Makefile targets require GNU Make plus
Docker Compose v2 (for example through WSL or Git Bash); the equivalent raw
Compose commands are listed below.

### Makefile targets

| Target | Command |
|---|---|
| `make up` | `docker compose up --build -d` |
| `make down` | `docker compose down` |
| `make test` | `docker compose --profile test run --rm test` |
| `make shell` | `docker compose exec app bash` |
| `make logs` | `docker compose logs -f app` |
| `make reset` | `docker compose --profile test down -v --remove-orphans` |
| `make ps` | `docker compose ps` |

### Raw Compose commands

```sh
docker compose up --build -d
docker compose --profile test run --rm test
docker compose exec app bash
docker compose logs -f app
docker compose --profile test down -v --remove-orphans
```

## Health endpoints

- `GET /health/live` returns `200 {"status":"ok"}`. It proves the web process
  is alive and does not check dependencies.
- `GET /health/ready` runs `SELECT 1` against PostgreSQL and returns
  `200 {"status":"ok"}` only when the database is reachable; otherwise it
  returns `503 {"status":"unavailable"}`.

The app container healthcheck uses `/health/ready`. The database container
must be healthy before `app` or `test` starts.

## Services and configuration

Compose defines:

- `app`: dev target of the multi-stage Dockerfile, source bind-mounted at
  `/app`, runs as non-root user `app`. Reads `APP_ENV`, `APP_PORT`, and
  `DATABASE_URL` from Compose.
- `db`: PostgreSQL 16 with a named `pgdata` volume, internal port `5432`,
  and `pg_isready` healthcheck. Its init script creates the isolated test
  database inside the same database service.
- `test`: test target under the `test` Compose profile, one-off pytest run,
  connecting to `<TEST_DB_NAME>` (`fridge_to_fork_test` by default).

`.env.example` documents every local variable. `.env` is git-ignored and must
never be committed or baked into the image.

| Variable | Purpose |
|---|---|
| `APP_ENV` | `development`, `test`, or `production`; the test service forces `test`. |
| `APP_PORT` | Host loopback port for the app (default `8000`). |
| `DB_NAME` | Development database name. |
| `DB_USER` | PostgreSQL application role. |
| `DB_PASSWORD` | Local-only PostgreSQL password; replace before shared use. |
| `TEST_DB_NAME` | Isolated disposable test database; must end in `_test`. |

## Test isolation and failure behavior

- The app fails startup with a clear message when required configuration is
  missing or invalid, without printing secret values.
- When `APP_ENV=test`, configuration is rejected unless the target database
  name ends in `_test`; the test service uses the separate
  `fridge_to_fork_test` database, not the development database.
- A missing/unreachable database makes `/health/ready` return `503` rather
  than a success-shaped response.

Focused smoke test:

```sh
docker compose --profile test run --rm test \
  tests/test_health.py::test_liveness_and_readiness_succeed_with_healthy_database
```

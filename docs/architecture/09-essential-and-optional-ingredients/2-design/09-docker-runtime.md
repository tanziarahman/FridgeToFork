# Docker Runtime and Container Plan

This is a logical runtime plan, not a Compose file. Feature 9 adds no
container; it reuses Feature 8's one-shot `data-prep` process in the shared
application image.

| Runtime | Role in Feature 9 | Change |
|---|---|---|
| `data-prep` — one-shot job (shared app image) | Runs classification batches and review application against staging snapshots | Reuse Feature 8's `data-prep`; no inbound port |
| `app` — shared application container | Serves search/detail reads of saved labels | No classifier key in this environment |
| `db` — shared application database | Snapshot-bound label rows, runs, and cache keys | Reuse existing service/volume |
| `test` — shared test profile | Runs Feature 9 tests with a fake classifier and disposable database | Reuse existing profile; not a Feature 9 service |

Environment (data-prep only, placeholder names until the stack is selected):
`APP_ENV=prepare`, `DATABASE_URL`, `SNAPSHOT_VERSION`, `REPORT_DIR`, and —
only when live classification is wired — the classifier provider key and model
settings. Reports are written to the host-visible reports volume
(`recipe-data/reports/<snapshot-version>/`) shared with Feature 8.

Feature 9 adds no classification worker, cache, queue, or review-UI container:
the offline classification batch runs as part of Feature 8's one-shot
`data-prep` process. This does not remove Feature 8's separately planned
nutrition-enrichment worker.

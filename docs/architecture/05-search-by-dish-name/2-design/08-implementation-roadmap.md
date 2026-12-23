# Implementation Roadmap

**Status:** Draft for review. This roadmap is not approval to implement.

## Decision gates

| Gate | Needed before | Required outcome |
|---|---|---|
| **Gate 0 — Shared runtime** | Any implementation | Select/reuse Feature 1's stack, Docker runtime, test runner, and exact paths/commands. |
| **Gate 1 — Local match contract** | Local fallback decision | Feature 8 evaluates local fuzzy matching and the owner approves the plausible-match threshold. |
| **Gate 2 — Provider and rights** | Web fallback | Select approved provider; settle terms, retention, source-permission evidence, extraction-size/quality limits, and cache key/freshness/expiry policy. |
| **Gate 3 — Extraction and result contract** | Web candidate integration | Feature 1, Feature 8, and Feature 6 agree on request/outcome shape, required extraction fields, source tags, and failure states. |
| **Gate 4 — Cost and reliability controls** | Provider-backed release | Approve request/page caps, end-to-end deadline, provider idempotency/status behavior, shared provider-wide quotas/concurrency/spend caps, usage accounting, and alerts. |

## Detailed slice plan

The numbered vertical slices, per-slice behavior/files/tests/checklists,
dependencies, and parallelism assessment are in the
[Feature 5 build roadmap](../4-build/00-roadmap.md). That build roadmap is
draft-only and remains gated by design approval and the decisions above.
Feature 1 Gate 0 is closed. Do not implement from this design roadmap alone.

## Open items at this planning checkpoint

- Resolve local-match threshold, web provider/terms, extraction quality, and
  cache permission/expiry.
- Agree Feature 1/8/6 request/outcome contracts and provider budgets.
- Reuse the approved runtime and approve the Feature 5 design before
  implementation.

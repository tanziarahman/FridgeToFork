# Implementation Roadmap

**Status:** Provisional design roadmap, written after the build-plan request.
It is not approval to implement.

## Decision gates

| Gate | Needed before | Required outcome |
|---|---|---|
| **Gate 0 — Runtime** | Any implementation | Select/reuse Feature 1 stack, Docker services, test runner, paths, and commands. |
| **Gate 1 — Candidate contracts** | Initial results | Features 4/5 agree on candidate IDs, source, rank, quality/nutrition states, and page continuation fields. |
| **Gate 2 — Presentation decisions** | Results/See more | Answer F6-D04–F6-D08 and approve initial cap, grouped layout, cards, paging, and preference status. |
| **Gate 3 — Detail handoff** | Selection | Feature 7 agrees on stable candidate/source/snapshot reference and stale-selection behavior (F6-D09). |

## Proposed vertical slices

1. **Shared Docker walking skeleton:** reuse/verify Feature 1's app/database/test
   foundation; one health smoke test passes. See
   `4-build/01-slice-docker-walking-skeleton.md`.
2. **Initial grouped result view:** render reliable local/web candidates from
   Features 4/5 with source, nutrition, and ingredient-match status.
3. **See more:** append continuation pages by source, preserve order, dedupe,
   and recover from page failures.
4. **Selection/detail handoff:** pass the selected candidate reference to
   Feature 7 and preserve the result page on stale/error outcomes.

The detailed behavior, files, error-first tests, and done checklists are in the
numbered slice docs under `4-build/`. Slices are serial; no safe parallel work
is identified.

## Approval gate

Review the design, owner decisions, and `4-build/00-roadmap.md` with its slice
documents. No application code or tests are authorized until the owner
approves the design/plan and the required gates are closed.

## Open items at this planning checkpoint

- Resolve F6-D04–F6-D09 and the Feature 4/5/7 candidate/detail contracts.
- Project stack/runtime and Feature 1 walking-skeleton status remain open.
- This design and the build plan require owner review; no implementation is
  authorized.

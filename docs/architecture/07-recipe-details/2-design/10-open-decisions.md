# Open Decisions Summary

The owner asked for no questions, so every item below carries a planner
decision (recorded in [`../3-decisions/01-planner-decisions.md`](../3-decisions/01-planner-decisions.md))
rather than a pending owner answer. They remain listed so a future reader can
see what was decided by default.

## Decisions taken by the planner

- **F7-D01 Ownership:** Feature 8 owns recipe records/read model; Feature 7
  owns the detail flow, comparison, substitutions, and related content.
- **F7-D02 Detail by path:** You have / You need only for ingredient search;
  dish search shows a plain ingredient list. Optional ingredients are never
  "needed".
- **F7-D03 Nutrition display:** per-nutrient KNOWN/ESTIMATED/UNAVAILABLE
  status from Feature 8; unavailable is never 0; Feature 7 never upgrades a
  status.
- **F7-D04 Substitutions:** deterministic curated lookup only; none available
  is a valid answer; the model never invents one.
- **F7-D05 Related content:** up to 2 articles + 2 videos, tool links only,
  section omitted on failure.
- **F7-D06 Images:** reuse validated references only, placeholder otherwise;
  no fetching or scraping.
- **F7-D07 Web details:** permitted-cache record or short-lived transient
  reference; expiry returns to preserved results.
- **F7-D08 Non-production scope:** no SLOs, backups, provider SLAs, analytics,
  or extra infrastructure; fakes in tests, live providers optional.

## Still dependent on other features

- Feature 1 Gate 0 runtime is approved and shared; the UI framework remains a
  separate project-level choice.
- Feature 8's read-model and nutrition-status contract, and Feature 6's
  selection-handle contract (F6-D09/F6-D11).

## Short open-items list

- Approve this design and the build plan.
- Reuse the shared runtime, then freeze the selection/read contracts.
- Implement slices in order; no production-readiness gate exists for this
  project.

No application code, tests, Docker configuration, dependencies, commits, or
pushes are authorized by this design draft.

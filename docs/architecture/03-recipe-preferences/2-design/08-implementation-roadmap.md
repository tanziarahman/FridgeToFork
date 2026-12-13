# Implementation Roadmap

This is a design-level sequence, not an approved slice plan. Exact files,
commands, and implementation slices belong in the feature's `4-build/` plan
after design review and project stack selection.

## Dependencies

```mermaid
flowchart LR
    A[Approve Feature 3 semantics and open decisions] --> B[Select/reuse Feature 1 stack and Docker runtime]
    B --> C[Freeze Feature 1/3 preference persistence and update contract]
    C --> D[Freeze Feature 3/8 search and quality contract]
    D --> E[Integrate Feature 4 and Feature 5 search requests]
    E --> F[Integrate Feature 6 status presentation]
    F --> G[Verify browser journeys and cross-feature fallback policy]
```

## Proposed phases

1. **Close design gates:** resolve the remaining diet-evidence, nutrition
   status, cross-feature contract, lifecycle, request-limit, and Feature 8
   fallback decisions.
2. **Reuse the shared runtime:** select the stack and test runner; verify or
   establish Feature 1's Docker app/database/test foundation. Do not duplicate
   root Docker files.
3. **Establish preference state and contract:** define typed values, partial
   update/per-field clear behavior, conversation ownership, atomic persistence,
   and revision checks.
4. **Build preference capture and editing:** present strict filters separately
   from the soft goal; preserve other fields when one changes; and implement the
   approved Skip, per-field clear, and conversation-reopen behavior.
5. **Apply preferences to recipe search:** Feature 8 enforces strict filters
   from authoritative data and adds soft-goal ordering after primary search
   relevance. Integrate both Feature 4 and Feature 5.
6. **Implement user-approved relaxation:** show no-match evidence, wait for the
   user's selected change, require confirmation for a suggested calorie value,
   persist only confirmed changes, and rerun.
7. **Present status and verify:** Feature 6 displays only upstream match and
   uncertainty statuses; test local and web paths, privacy boundaries, and
   browser journeys.

Each phase must be decomposed into small vertical slices in the separate
`4-build/` plan. This document does not authorize implementation.

# Implementation Roadmap

This mirrors the build roadmap in [`../4-build/00-roadmap.md`](../4-build/00-roadmap.md);
exact files and commands belong there after the stack is selected.

## Dependencies

```mermaid
flowchart LR
    A[Approve design and shared runtime] --> B[Freeze classification contract and thresholds]
    B --> C[Offline batch with fake classifier]
    C --> D[Confidence gate and operator review]
    D --> E[Search and detail consumption]
    C --> F[Live provider wiring and cache reuse]
```

## Proposed phases

1. **Close gates:** approve this design, reuse Feature 1's stack/Docker
   foundation, and freeze the Feature 9 contract with Feature 8.
2. **Fake-first batch:** dry-run, classify a staging snapshot with the fake,
   store labels, emit the coverage report; prove resume/idempotency.
3. **Quality gate:** thresholds, invalid-output handling, and the operator
   review step.
4. **Consumption:** Features 4/7 read approved labels; uncertain recipes stay
   separate; prove no request-time classification.
5. **Live wiring (optional demo step):** real provider behind the data-prep
   environment, cache-key reuse across snapshots.

Each phase is decomposed into vertical slices in `4-build/`. This document
does not authorize implementation.

# Implementation Roadmap

This mirrors the build roadmap in [`../4-build/00-roadmap.md`](../4-build/00-roadmap.md);
exact files and commands belong there after the stack is selected.

## Dependencies

```mermaid
flowchart LR
    A[Approve Feature 7 design and shared runtime] --> B[Freeze selection and Feature 8 read contract]
    B --> C[Local detail page]
    C --> D[Ingredient comparison and substitutions]
    C --> E[Web detail with cache and transient states]
    D --> F[Related articles and videos]
    E --> F
```

## Proposed phases

1. **Close gates:** approve this design, reuse Feature 1's stack/Docker
   foundation, and freeze the selection/read/nutrition-status contracts.
2. **Local detail first:** selection → summary, ingredients, steps, nutrition
   with statuses.
3. **Ingredient comparison:** You have / You need for the ingredient path and
   tool-backed substitutions.
4. **Web detail:** permitted-cache and transient references with
   **From the web** attribution and safe expiry.
5. **Related content:** optional Learn more from validated tool links.

Each phase is decomposed into vertical slices in `4-build/`. This document
does not authorize implementation.

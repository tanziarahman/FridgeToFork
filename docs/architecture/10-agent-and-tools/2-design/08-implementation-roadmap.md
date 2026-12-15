# Implementation Roadmap

This mirrors the build roadmap in [`../4-build/00-roadmap.md`](../4-build/00-roadmap.md);
exact files and commands belong there after the stack is selected.

## Dependencies

```mermaid
flowchart LR
    A[Approve design and shared runtime] --> B[Freeze tool contracts and error taxonomy]
    B --> C[Registry and deterministic dispatch with fake tools]
    C --> D[Fake-LLM interpretation and phrasing]
    D --> E[Wire real tool adapters for both chains]
    E --> F[Guardrail scenarios and browser journeys]
```

## Proposed phases

1. **Close gates:** approve this design, reuse Feature 1's stack/Docker
   foundation, and freeze tool contracts with the owning features.
2. **Fake-first dispatch:** registry, validation, envelope propagation, and
   typed-path execution against fake tools.
3. **Model boundary:** fake-LLM intent parsing/clarification and constrained
   phrasing; prove typed paths never call the model.
4. **Real adapters:** bind each contract to its owning feature's behaviour,
   including the single web-fallback trigger and preference reruns.
5. **Guardrail scenarios:** injection, stale, and failure cases verified
   end-to-end; optional live model wiring behind Feature 1 settings.

Each phase is decomposed into vertical slices in `4-build/`. This document
does not authorize implementation.

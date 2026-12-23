# Search Results — Design

**Status:** Draft for owner review. The grouped one-page layout is a
recommendation, not an owner decision. The provisional build plan was drafted
first at the owner's request. This design does not select the application
stack and is not approval to implement.

## Read in order

1. [Options and decision](00-options-and-decision.md)
2. [Vision and goals](01-vision-and-goals.md)
3. [System architecture and runtime](02-system-architecture.md)
4. [Domain model](03-domain-model.md)
5. [Boundary workflows](04-workflows.md)
6. [Guardrails and security](05-guardrails-and-security.md)
7. [Reliability and scalability](06-reliability-and-scalability.md)
8. [Testing strategy](07-testing-strategy.md)
9. [Implementation roadmap](08-implementation-roadmap.md)
10. [Docker runtime](09-docker-runtime.md)
11. [Open decisions](10-open-decisions.md)
12. [Owner decision register](../3-decisions/01-owner-decisions.md)
13. [Build roadmap and numbered slices](../4-build/00-roadmap.md)
14. [Independent design review](../3-decisions/02-design-review.md) — pending
    reviewer findings and dispositions.

## Scope

Feature 6 presents candidates returned by Features 4 and 5, groups and formats
them, supports “See more,” and passes selection to Feature 7. It does not search,
rank, calculate nutrition, persist results, or create a separate service.

## Open items at this planning checkpoint

- F6-D04–F6-D09 and F6-D13–F6-D14 remain pending owner/feature-owner
  decisions. F6-D10 and F6-D12 are resolved: uncertain/near-miss/similar
  candidates appear separately, outside the reliable top three, using explicit
  classifications from Features 4/5.
- F6-D11 is resolved: transient web details may open through a short-lived
  reference only when source terms permit; no durable cache is added.
- The Feature 4/5 candidate contract and Feature 7 detail contract must be
  approved.
- Feature 1 Gate 0 runtime is approved. The UI framework remains a separate
  project-level decision.
- The design and build plan require owner review before implementation.

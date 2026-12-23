# Start a Recipe Search — Design

**Status:** Draft for owner review. The owner selected the structured-request
approach (Option A). Feature 1 Gate 0 runtime is approved; the UI framework and
external providers remain open. This is not approval to implement.

## Read in order

1. [Options and decision](00-options-and-decision.md)
2. [Vision and goals](01-vision-and-goals.md)
3. [System architecture](02-system-architecture.md)
4. [Domain model](03-domain-model.md)
5. [Boundary workflows](04-workflows.md)
6. [Guardrails and security](05-guardrails-and-security.md)
7. [Reliability and scalability](06-reliability-and-scalability.md)
8. [Testing strategy](07-testing-strategy.md)
9. [Implementation roadmap](08-implementation-roadmap.md)
10. [Docker runtime and containers](09-docker-runtime.md)
11. [Open decisions summary](10-open-decisions.md)
12. [Build roadmap and numbered slices](../4-build/00-roadmap.md) — draft,
     blocked on design and remaining owner decisions.
13. [Independent design review](../3-decisions/01-design-review.md) — numbered
    security, reliability, cost, and simplicity findings with dispositions.
14. [Owner decision register](../3-decisions/02-owner-decisions.md) — every
    open question, recommendation, and pending owner answer/reason.

## Scope

Feature 2 lets a user choose one of two paths in the single Recipe Agent,
provide path-specific input, and submit a structured request. Recipe matching,
preferences, result presentation, and web fallback belong to other feature
work.

Feature 1 owns the UI, identity/session boundary, conversations, and application
orchestration. Feature 8 owns recipe catalog/search modules. Feature 2 adds the
path-specific UI and typed request contract; it does not add another
orchestration owner, agent, or service.

No application code, tests, or Docker configuration is included here.

## Open items at this planning checkpoint

- Owner answers remain pending for conversation persistence, handoff semantics,
  cuisine eligibility, limits/budgets, reload recovery, and path-switch reset.
- Feature 1's account-required search policy is inherited and resolved.
- Review dispositions are recorded; deferred items remain gates for owner
  approval.
- Design approval and the required owner decisions are required before
  implementation; reuse the approved Gate 0 runtime.

# Search by Dish Name — Design

**Status:** Draft for owner review. Option A, reuse of the existing modular
monolith, is selected. This design does not select the application stack or web
provider and is not approval to implement.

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
    blocked on design/stack approval.
13. [Independent design review](../3-decisions/01-design-review.md) — findings
    and dispositions are added after independent review.
14. [Owner decision register](../3-decisions/02-owner-decisions.md) — open
    questions, recommendations, and pending owner answers/reasons.

## Scope

Feature 5 searches the local catalogue for a user-named dish, invokes the
existing web-search/extraction boundary when no plausible local result exists,
and returns only validated local or web-sourced candidates. Feature 1 owns
application and web-tool orchestration. Feature 8 owns catalogue search and
validation/persistence of permitted web-recipe data. Feature 6 owns result
presentation and selection.

No separate service, database, worker, or provider integration is introduced.
No application code, tests, or Docker configuration is included here.

## Open items at this planning checkpoint

- Feature 8's fuzzy threshold, provider, cache rules, and budgets remain open.
- Feature 1/8/6 contracts and Feature 3 preference integration remain open.
- The project stack, owner decisions, independent review, and design approval
  remain prerequisites to implementation.

## Open items at this planning checkpoint

- Calibrate the local plausible-match threshold with Feature 8's search
  evaluation.
- Select an approved web provider and settle quotas, terms, retention, cost,
  request caps, and timeout policy.
- Define extraction quality and source-permission evidence for caching.
- Confirm request/result ownership and integration with Features 1, 3, 6, and 8.
- Settle conversation persistence through Feature 1/Feature 2.
- The project stack and design approval remain prerequisites to implementation.

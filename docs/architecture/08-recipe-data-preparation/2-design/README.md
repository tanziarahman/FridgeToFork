# Recipe Data Preparation — Design

**Status:** Draft for owner review. Independent design findings and
dispositions are recorded in [the review report](../3-decisions/01-design-review.md).
The owner selected
snapshot-plus-background enrichment and a strict quality gate for hard
nutrition targets. The full design still needs approval before implementation.

## Read in order

1. [Options and recommendation](01-options-and-decision.md)
2. [System architecture](02-system-architecture.md)
3. [Domain model](03-domain-model.md)
4. [Component workflows](04-workflows.md)
5. [Technical decisions](05-technical-decisions.md)
6. [Guardrails and reliability](06-guardrails-and-reliability.md)
7. [Testing strategy and roadmap](07-testing-and-roadmap.md)
8. [Docker runtime/container plan](08-docker-runtime.md)
9. [Open decisions](09-open-decisions.md)
10. [Independent design review](../3-decisions/01-design-review.md)
11. [Build roadmap and numbered slices](../4-build/00-roadmap.md)

## Confirmed product direction

- Search the prepared local datasets first.
- Use nutrition only when a user requests it; otherwise it is optional
  informational data.
- For hard nutrition targets, only use records that pass agreed quality
  checks; mark uncertain results as estimates or near-misses.
- If no reliable local match exists, search the web and identify
  web-sourced recipes.
- For missing nutrition, use the existing USDA-backed code asynchronously
  when the ingredient data is sufficient; cache usable results for future
  searches.
- The application architecture remains the already approved modular
  monolith with application-owned data. The implementation stack is not
  selected.

No application code, tests, Docker configuration, or data files are included.

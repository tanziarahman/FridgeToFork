# Recipe Preferences — Design

**Status:** Independently reviewed draft for owner review. Preference behavior
and architecture direction are recorded in the owner decision register;
review findings and dispositions are in the
[independent design review](../3-decisions/02-design-review.md). Shared
contracts, nutrition eligibility, and cross-feature alignment remain open.
Gate 0 runtime is approved; the UI framework and external providers remain open.
This is not approval to implement.

## Read in order

1. [Discovery notes](../1-discovery/01-discovery-notes.md)
2. [Options and decision](00-options-and-decision.md)
3. [Vision and goals](01-vision-and-goals.md)
4. [System architecture](02-system-architecture.md)
5. [Domain model](03-domain-model.md)
6. [Boundary workflows](04-workflows.md)
7. [Guardrails and security](05-guardrails-and-security.md)
8. [Reliability and scalability](06-reliability-and-scalability.md)
9. [Testing strategy](07-testing-strategy.md)
10. [Implementation roadmap](08-implementation-roadmap.md)
11. [Docker runtime](09-docker-runtime.md)
12. [Open decisions](10-open-decisions.md)
13. [Owner decision register](../3-decisions/01-owner-decisions.md)
14. [Independent design review](../3-decisions/02-design-review.md)
15. [Build roadmap and numbered slices](../4-build/00-roadmap.md)

## Scope summary

Feature 3 defines the preference vocabulary and conversation-scoped behavior.
Feature 1 owns identity, UI/orchestration, and durable conversation storage.
Feature 8 remains the authority for applying preferences to recipe data and
returning data-quality and match-status evidence. Features 4 and 5 retain their
ingredient/dish search responsibilities; Feature 6 presents results.

The shared runtime foundation is approved under Feature 1 Gate 0. The UI
framework and external providers remain open. No new service, database, cache,
worker, or provider is proposed for Feature 3.

## Approval gate

Review the design, resolve the open items, and approve the implementation plan
before writing application code or tests. Follow the project Build Playbook and
Docker-first, test-first workflow after approval.

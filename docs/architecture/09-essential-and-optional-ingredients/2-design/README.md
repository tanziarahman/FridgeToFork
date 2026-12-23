# Essential and Optional Ingredients — Design

**Status:** Planner-written draft. No owner questions were asked; decisions are
recorded as planner defaults in the
[planner decision register](../3-decisions/01-planner-decisions.md). This
project will not go into production, so production hardening is intentionally
out of scope. The design and stack still require review before implementation.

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
13. [Planner decision register](../3-decisions/01-planner-decisions.md)
14. [Design review](../3-decisions/02-design-review.md)
15. [Build roadmap and numbered slices](../4-build/00-roadmap.md)

## Scope summary

Feature 9 classifies each recipe's canonical ingredients as ESSENTIAL or
OPTIONAL, offline during data preparation, and saves the labels with
confidence and review state. Feature 8 runs and stores the batch;
Features 4/7 read the saved labels. No classification ever happens during a
user search, and no new service, worker, or cache container is introduced.

## Approval gate

Review the design and build plan and settle the Feature 8/4/7 contract
gates before writing application code or tests. Reuse Feature 1's approved
shared runtime. Follow the project Build
Playbook and the Docker-first, test-first workflow after approval.

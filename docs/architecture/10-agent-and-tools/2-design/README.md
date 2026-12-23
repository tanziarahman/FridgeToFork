# Agent and Tool Responsibilities — Design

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

Feature 10 defines the nine application tools, their validated call/result
contracts, the shared error taxonomy, the two deterministic chain sequences,
and the strict boundary on what the language model may decide or say. Feature
1 executes turns; Features 3–9 own each tool's behaviour. No agent service,
framework commitment, or new container is introduced.

## Approval gate

Review the design and build plan and settle the Feature 1 context and per-tool
contract gates before writing application code or tests. Reuse Feature 1's
approved runtime. Follow the project
Build Playbook and the Docker-first, test-first workflow after approval.

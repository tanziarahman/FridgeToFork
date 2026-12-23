# Accounts and Access — Architecture Options and Decision

## Context

The Recipe Agent has two user journeys: search recipes using available
ingredients, or search for a named dish. Both use preferences, recipe data,
results, and recipe details. Dish search may fall back to the web; related
articles and videos are optional. Search, filtering, comparison, and ranking
belong in application tools rather than being delegated to free-form LLM output.

The product is at the planning stage, the initial recipe collection is about
6,000 records, and the owner has approved the modular-monolith direction and
shared Gate 0 runtime. The owner has
approved the overall direction of managed authentication plus application-owned
product data.

## Option A — Modular monolith (recommended)

One application deployment contains the UI and cohesive backend modules for
accounts integration, conversations, recipe search, preferences, recipe
details, and web tools. A managed identity provider performs authentication.
The application backend owns access to the recipe and user-conversation data
in one relational data store. Recipe-data preparation can initially be a
one-off command/job using the same application image.

**Advantages**

- One application boundary is straightforward to develop, test, and run in
  Docker.
- A single backend can consistently enforce conversation ownership, export,
  deletion, and recipe-access rules.
- Modules provide internal separation without requiring network calls between
  parts of the product.
- It is simple to evolve the recipe workflow while requirements are still
  changing.

**Disadvantages**

- The application deploys and scales as one unit.
- Clear module boundaries are needed to prevent the monolith from becoming
  tightly coupled.
- Long-running enrichment work may eventually need a separate worker.

**Complexity:** Low to moderate.  
**Scalability:** Suitable for the initial product; application instances can
scale horizontally, subject to database and external-provider capacity.  
**Maintainability:** Good while modules and data ownership remain explicit.

## Option B — Service-oriented application

The UI, application API/agent orchestrator, recipe-search service, and
background enrichment worker are separate deployable services. They communicate
through versioned APIs or a queue. Managed authentication remains a separate
identity boundary; the application services use a database or databases for
their domain data.

**Advantages**

- Search, chat orchestration, and background enrichment can scale independently.
- A queue can isolate slow or retryable enrichment from interactive requests.
- Separate teams or future product surfaces can work against explicit service
  contracts.

**Disadvantages**

- Adds network failure modes, service contracts, deployment and observability
  work, and data-consistency decisions.
- Requires queue operations and reliable retry/idempotency behavior if
  background jobs are used.
- More services do not automatically improve performance for a dataset of the
  current size.

**Complexity:** High relative to the project’s current stage.  
**Scalability:** More independent scaling options, with additional operational
cost.  
**Maintainability:** Useful at larger scale or with independent teams; can be
harder to change early because one feature crosses multiple service boundaries.

## Trade-off and decision

**Decision — use Option A as the design direction.** The owner approved this
option. The project has shared workflows and a modest initial dataset, while
its stack and product policies are still being decided. A modular monolith
avoids premature distributed-system complexity and preserves clear internal
seams. A worker or separate service can be introduced later if measured
enrichment volume, latency, or team ownership justifies it.

Gate 0 separately selected Python 3.12, FastAPI/Uvicorn, PostgreSQL 16,
pytest, and the shared Docker runtime. This decision does not select the UI
framework, identity vendor, LLM, web-search API, or nutrition API. Those remain
open decisions; see `08-open-decisions.md`.

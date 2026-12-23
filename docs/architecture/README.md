# Architecture

## Done

- `13-coding-standards.md` — initial, stack-neutral coding standards.
- `01-accounts-and-access/README.md` and
  `01-accounts-and-access/4-build/00-gate-0-runtime-foundation.md` — Gate 0
  approved stack and Phase 5 Docker walking skeleton (Python 3.12, FastAPI,
  PostgreSQL 16, pytest); `make up` and `make test` verified.

## Planning

- `recipe-agent-features.md` — planned feature inventory, including the
  owner-confirmed sign-up and sign-in scope and remaining product questions.
- `02-start-a-recipe-search/1-discovery/01-discovery-notes.md` — Feature 2
  discovery notes for the two-path recipe-search entry flow.
- `02-start-a-recipe-search/2-design/` — draft Feature 2 design for a typed
  request handoff through the existing modular monolith. The account-required
  policy is inherited from Feature 1; persistence, cuisine threshold,
  and handoff contract remain open. Gate 0 runtime is approved; UI/provider
  choices remain open. Owner review is required before
  implementation.
- `02-start-a-recipe-search/3-decisions/` — independent design-review findings
  and Feature 2 owner decision register; Gate 0/runtime decisions are closed,
  while product and handoff answers remain pending.
- `02-start-a-recipe-search/4-build/` — draft roadmap and four vertical-slice
  documents. Reuse the completed shared Docker walking skeleton; implementation
  remains blocked on design approval and required product decisions.
- `03-recipe-preferences/` — Feature 3 owner-confirmed discovery and draft
  design. Gate 0 is approved; cross-feature contracts, diet evidence, and
  remaining open decisions require review; implementation is not approved.
- `04-search-by-ingredients/` — Feature 4 discovery and owner decisions plus
  owner-approved design and numbered build plan for local ingredient search.
  Slices 1–3 are implemented; Feature 8 provider adoption and downstream
  contracts remain before integration.
- `05-search-by-dish-name/` — Feature 5 discovery notes for local fuzzy search,
  web fallback, extraction validation, and permitted caching; draft design,
  decisions, and numbered build slices are ready for owner review. Independent
  review dispositions and provider/match decisions remain open.
- `06-search-results/` — Feature 6 discovery and initial owner decisions for
  candidate lists, “See more,” and nutrition display; a provisional numbered
  build plan and draft design are ready for owner review. Open decisions and
  design/plan approval remain before implementation.
- `07-recipe-details/` — Feature 7 planner-written discovery, draft design,
  planner decisions, design review, and numbered build plan for the recipe
  detail page, ingredient comparison/substitutions, web details, and related
  content. Feature 6/8 contracts remain to be closed; the shared runtime is
  approved. Implementation is not approved.
- `01-accounts-and-access/2-design/` and
  `01-accounts-and-access/4-build/00-roadmap.md` — Feature 1 design and draft
  numbered vertical-slice plan for accounts, authentication, and account-owned
  chat history. The modular-monolith direction and Gate 0 runtime are approved;
  UI, identity, and external-provider decisions remain open.
- `08-recipe-data-preparation/1-discovery/01-discovery-notes.md` and
  `08-recipe-data-preparation/2-design/` — Feature 8 discovery and draft
  architecture for USDA-backed recipe data, quality-gated local search,
  background enrichment, and web fallback. The design and build plan are
  owner-approved; Gate 1 is closed and Gate 2 policy/role thresholds are
  approved, while provider/mapping details remain gated.
- `08-recipe-data-preparation/3-decisions/01-design-review.md` — independent
  security, reliability, cost, and simplicity findings with dispositions.
- `08-recipe-data-preparation/4-build/00-roadmap.md` — approved roadmap with
  numbered vertical slices, dependencies, and parallelism boundaries. Feature
  8 Slices 1–2 are complete (import, quality report, explicit atomic
  promotion); Slice 4 remains the typed Feature 4 catalogue provider.
- `09-essential-and-optional-ingredients/` — Feature 9 planner-written
  discovery, draft design, planner decisions, design review, and numbered
  build plan for offline essential/optional ingredient classification.
  Shared runtime is approved; Feature 8/4/7 contracts remain to be closed;
  implementation is not approved.
- `10-agent-and-tools/` — Feature 10 planner-written discovery, draft design,
  planner decisions, design review, and numbered build plan for the nine-tool
  registry, deterministic two-chain orchestration, and the LLM boundary.
  Shared runtime is approved; per-tool contracts remain to be closed;
  implementation is not approved.

## Next

- Define the project vision and goals.
- Choose the UI framework and external identity/model/search providers; the
  shared runtime foundation is already approved.

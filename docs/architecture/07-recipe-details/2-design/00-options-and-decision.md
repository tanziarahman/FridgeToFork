# Options and Decision

## Context

Feature 6 hands Feature 7 a selected candidate. Feature 8's roadmap already
includes a recipe-detail read module in its local dish-search slice, so the
first question is where the detail page lives. The overview requires the detail
page to compare the user's ingredients, offer substitutions, and optionally
show related articles/videos — none of which belong to the catalogue read
model.

## Options

### A. Feature 7 is the detail flow; Feature 8 supplies the record — selected

Feature 8 exposes a read-only recipe record (local snapshot, permitted web
cache, or validated transient extraction). Feature 7 owns selection resolution
(with Feature 1), page assembly, ingredient comparison, substitutions, and
related-content calls.

- **Benefits:** One owner for the detail page; no duplicate recipe storage;
  matches Feature 6's documented handoff and Feature 1's orchestration role.
- **Costs:** Needs one agreed read contract with Feature 8.
- **Deployment:** Logical modules in the existing application; no new service
  or container.

### B. Keep details inside Feature 8's dish-search slice

- **Benefits:** No new feature boundary.
- **Costs:** Ingredient comparison, substitutions, and related content would
  leak into the data-preparation feature, and ingredient-path details would
  have no clear owner.
- **Deployment:** No new service, but a muddier boundary.

### C. Feature 6 builds details from card data

- **Benefits:** Fewest moving parts.
- **Costs:** Cards lack steps, full ingredients, and nutrition detail; the
  results view would become a second source of recipe data and could show the
  wrong recipe for a stale card.
- **Deployment:** Wrong layer; rejected.

## Decision

**Option A is selected** (planner decision F7-D01). Feature 8 owns recipe
records; Feature 7 owns the detail flow and everything assembled around the
record. Feature 8's slice-3 "recipe detail/read module" is that read model —
it is not a competing detail page.

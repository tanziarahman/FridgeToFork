# Options and Decision

## Context

Feature 3 supplies consistent preference behavior to ingredient and dish-name
searches. Confirmed product behavior distinguishes strict diet/calorie filters
from a soft nutrition goal. Feature 1 owns conversation state; Feature 8 owns
catalogue and nutrition-quality decisions.

## Options

### A. Feature 3 evaluates recipe candidates

Feature 3 receives candidate recipes from the search features and centrally
filters and re-ranks them.

- **Benefits:** One place appears to apply preference semantics across search
  paths.
- **Costs:** It duplicates or bypasses Feature 8's authoritative catalogue,
  nutrition-quality, and candidate-classification rules. Candidate data would
  need to cross an additional boundary before results can be trusted.
- **Deployment:** Logical module only; no new service or container.

### B. Feature 3 owns preference behavior; Feature 8 evaluates recipe data —
recommended and selected

Feature 3 defines the typed preference contract, validation, merge/update
semantics, and no-match relaxation behavior. Feature 1 persists preferences
with the conversation and orchestrates the flow. Feature 8 applies strict
filters to its authoritative recipe and quality data and returns explicit
candidate evidence, including eligible soft-goal data. Features 4/5 apply that
evidence only after their primary ingredient-fit/dish-relevance ordering.

- **Benefits:** Preserves the existing ownership boundaries and keeps
  data-quality decisions next to the recipe data they evaluate.
- **Costs:** Requires a reviewed, shared contract between Features 1, 3, 4, 5,
  6, and 8. Feature 8's documents must reflect the resolved rule that a
  preference-only miss does not trigger web fallback.
- **Deployment:** Logical modules in the existing application; no new service
  or container.

## Decision

The owner selected **Option B**. Feature 3 owns the meaning and lifecycle of
preferences; Feature 8 owns applying them to recipe records. This avoids
duplicating catalogue quality logic and is consistent with the modular-monolith
boundary already documented for Features 1 and 8.

The option selection does not approve the complete design or authorize
implementation. See the [owner decision register](../3-decisions/01-owner-decisions.md).

# Slice 2 — Local Dish Lookup

## Goal

Send a typed dish-name request through Feature 1 to Feature 8 and return local
candidates with an explicit plausible/weak/no-match status.

## Behavior

- Require a signed-in account and resolve conversation ownership through
  Feature 1.
- Send a validated dish-name intent directly to the existing Feature 1
  orchestrator; do not use an LLM to parse the typed dish name before local
  lookup.
- Feature 8 searches one pinned active catalogue snapshot and reports its
  explicit local match status.
- If a candidate is plausible, pass source-tagged local candidates to Feature 6.
- If candidates are weak or absent, return a distinct local-miss status for
  Slice 3; do not call web tools yet.
- Feature 5 does not add a cuisine selector. Feature 3 preferences are not
  required in the baseline slice.

## Files it may touch

Logical boundaries, with exact paths frozen at Gate 0:

- Feature 1's existing typed request/orchestrator path.
- Feature 8's existing fuzzy catalogue-search contract only if it does not
  already return explicit plausible/weak/none status.
- Feature 6's existing candidate contract/view only as needed to show local
  candidates; do not duplicate result presentation.
- `tests/application/`, `tests/integration/`, and focused result-component
  tests under the established test layout.

Do not add a Feature 5 handler, service, database, or fuzzy-search algorithm.

## Tests — errors first

1. Empty/whitespace dish name is rejected before catalogue lookup.
2. Missing/expired session or foreign conversation cannot dispatch or read
   another user's data.
3. Database/catalogue failure is distinct from a legitimate no-local-match
   result.
4. Weak candidates are not labeled plausible; threshold behavior follows the
   approved Feature 8 evaluation.
5. A plausible local match returns source-tagged candidates and does not invoke
   the LLM or web provider before local search.

## Done checklist

- [ ] F5-D01 local-match threshold is approved with Feature 8.
- [ ] Typed dish intent and explicit local status use the existing Feature 1/8
  contract.
- [ ] Local search pins one active snapshot and returns provenance.
- [ ] Feature 6 receives local candidates without duplicated UI/search logic.
- [ ] Focused contract/integration tests pass in Docker.

## Open items before execution

- Close Gates 0–1 and confirm the Feature 1/8/6 request and outcome contract.
- Design and plan approval are required before implementation.

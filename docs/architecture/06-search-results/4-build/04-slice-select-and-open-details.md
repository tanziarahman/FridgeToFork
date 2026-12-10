# Slice 4 — Select Result and Open Details

## Goal

Pass the user's chosen candidate to Feature 7 and display the matching recipe
details without losing source or snapshot identity.

## Behavior

- Selecting a card sends its stable candidate ID and local/web source reference
  to the existing Feature 1/Feature 7 detail path.
- Local candidates retain the catalogue snapshot/recipe reference. Web
  candidates retain the permitted cache or short-lived transient reference and
  source URL.
- Feature 7 remains authoritative for recipe details; Feature 6 does not build
  details from card text.
- If a candidate is stale, unavailable, or no longer permitted, return to the
  result list with a clear error and preserve the visible results.
- Browser verification covers both ingredient and dish-name result sets,
  including local and web source groups.

## Files it may touch

Logical boundaries, with exact paths frozen at Gate 0:

- `src/ui/search-results/` — selection action and return/error state.
- Feature 1's existing route and Feature 7's detail contract only as needed
  for candidate identity/source handoff.
- `tests/ui/search-results/`, `tests/integration/`, and browser tests under the
  established project test layout.
- Verification evidence under `docs/architecture/06-search-results/5-results/`.

Do not duplicate Feature 7 recipe-detail storage or authorization.

## Tests — errors first

1. Selecting a stale/missing candidate returns a safe error and does not open
   unrelated recipe data.
2. A web candidate whose cache/source reference is unavailable does not render
   local details under a web label or vice versa.
3. A foreign-account/conversation candidate is rejected by Feature 1/7
   ownership checks.
4. A valid local candidate opens the matching recipe details.
5. A valid web candidate opens details with **From the web** source attribution.
6. A transient web reference opens while valid, expires as designed, and does
   not become a durable cache entry.

## Done checklist

- [ ] F6-D09 stable candidate/source/snapshot handoff is agreed with Feature 7.
- [ ] Feature 7 performs authoritative detail lookup and access checks.
- [ ] Stale, unavailable, and source-mismatched candidates fail safely.
- [ ] Full Docker test suite and planned browser journeys pass; evidence is
  recorded under `5-results/`.

## Open items before execution

- Close Gate 3 with Feature 7 and confirm the candidate/detail contract,
  including the F6-D11 transient-reference rule.
- Resolve remaining Feature 6 owner decisions and design-review findings.
- Owner approval of the design and build plan is required before implementation.

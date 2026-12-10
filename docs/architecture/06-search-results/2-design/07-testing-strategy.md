# Testing Strategy

Testing is planned only. No application language, test runner, command, or
Docker configuration is selected.

## Unit tests

- Map local and web candidates into the card view without changing source,
  rank, match, or quality status.
- Format calories as known, estimated, or unavailable; missing never becomes
  zero.
- Treat calories as known only when amount, unit, serving basis, and provenance
  are present; otherwise downgrade to estimated/unavailable.
- Apply the initial reliable-result limit without filling with weak candidates.
- Keep uncertain/near-miss/similar candidates outside the reliable result count.
- Preserve upstream order within source groups.
- Deduplicate appended candidates by stable ID/source.
- Format missing-ingredient state and source labels without inventing fields.

## Contract and integration tests

- Feature 4/5 candidate-page shape agrees with the Feature 6 view adapter.
- Candidate continuation references pass through unchanged to the owning
  search module and remain bound to account/conversation/search generation.
- Pending source status references are scoped and reconcile an existing
  operation; they cannot dispatch a duplicate search.
- Feature 7 selection uses an opaque handle that Feature 1 resolves to
  server-owned candidate/source/snapshot details.
- Feature 1 enforces account/conversation ownership for result retrieval and
  detail selection.
- Revoked/deleted conversations and expired, cross-account, or stale selection
  handles are rejected.
- Unknown/estimated nutrition, missing optional fields, and source/quality
  statuses retain their semantics through the boundary.
- Pagination failure, duplicate/stalled cursors, late responses from
  superseded searches, stale candidates, and Feature 7 failures do not erase or
  misroute prior results.
- Page-request/replay/coalescing/failure counters are emitted without recording
  dish names, candidate payloads, or source page content.
- Use fake candidate/detail providers and an isolated test database; no live
  web/LLM/nutrition provider calls.
- Source-scoped outcomes preserve successful results when another source is
  pending or unavailable.

## Component tests

- Local and **From the web** sections render separately when both have results.
- Web cards show source attribution; missing source URLs never create links.
- Malformed/hostile source and image URLs never render or load; transient
  handles never appear in URLs, history, referrers, telemetry, or logs.
- Fewer than three reliable results show fewer cards.
- Weak candidates do not fill the initial result set.
- Uncertain/near-miss/similar candidates render only in **Other possibilities**
  with an explanatory status.
- Estimated/unavailable calories are labeled distinctly.
- See more appends to the correct section, preserves order, and does not
  duplicate existing candidates.
- A new search discards late pages from the prior search generation.
- Partial success keeps available source results visible and labels the
  unavailable/pending source.
- A pending result can be checked/reconciled without starting another search;
  results from a completed pending operation append to the same result set.
- Loading/error/end-of-list states are clear and accessible.
- Selecting a card passes its authoritative identity/source reference onward.

## Browser end-to-end tests in Docker

1. Ingredient search returns local results; verify order, missing-ingredient
   status, and no web section.
2. Dish search returns local results; verify local candidates are not
   relabeled as web.
3. Dish search returns validated web results; verify separate section and
   **From the web** attribution.
4. Show one/two reliable results; verify no weak filler appears.
5. Estimated/unavailable calories display correctly.
6. See more appends both local and web results without duplicates and preserves
   already loaded cards on error.
7. Select local and web candidates and verify Feature 1 resolves an opaque
   handle to the matching Feature 7 detail record.
8. Simulate stale candidate and Feature 7 failure; verify return to the
   preserved result list.
9. Simulate an expired transient web detail reference; verify safe rejection and
   no durable cache write.

## Highest-priority error cases

1. Missing/mismatched candidate data renders a misleading or wrong-source card.
2. Cross-account/conversation or stale handles expose the wrong candidate.
3. Unknown calories appear as zero or exact without basis/provenance.
4. A web candidate loses its source tag/link provenance or hostile URL is loaded.
5. Paging error clears existing results, stalls, or duplicates expensive work.
6. Stale/foreign candidate selection opens unrelated details.
7. Weak candidates fill the list when fewer reliable results exist.

Run focused, full, and browser tests in Docker. Exact commands are established
after Gate 0.

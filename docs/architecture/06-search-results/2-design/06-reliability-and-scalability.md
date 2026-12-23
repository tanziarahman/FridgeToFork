# Reliability and Scalability

## Result-state behavior

- Display a bounded loading state while the initial candidate page is received.
- Preserve upstream rank, source grouping, and already loaded cards.
- A failed See-more request clears the list's loading state; existing cards
  remain visible and retryable.
- Serialize/coalesce duplicate See-more requests for the same search generation
  and cursor before backend/provider work. If a cursor repeats without forward
  progress, return a bounded stalled-page error and preserve loaded results.
- When a new search begins, discard late page responses from a superseded
  search generation.
- Deduplicate appended candidates by stable ID/source.
- A stale/missing selected candidate returns a typed error and preserves the
  result list.
- An expired transient web detail reference returns a clear unavailable state;
  it does not silently convert to a saved/cache-backed recipe.
- Uncertain/near-miss/similar candidates remain separate from reliable results
  through loading, paging, and retry states.
- Distinguish no results, no reliable results, pending search, unavailable
  source, and retryable pagination failure.
- A pending/unknown upstream operation exposes an opaque status reference.
  Checking it must reconcile the existing operation through Feature 1, not
  submit a new search.
- Preserve successful source groups when another source is pending or
  unavailable; expose partial success rather than failing the entire list.

## Nutrition and data quality

- Keep `KNOWN`, `ESTIMATED`, and `UNAVAILABLE` nutrition states distinct.
- Treat calories as known only when amount, unit, serving basis, and provenance
  are supplied and validated; otherwise show estimated/unavailable.
- Do not block a candidate solely because optional display data (image, time,
  nutrition) is missing; show a placeholder/status instead.
- Do not infer nutrition, ingredient matches, or preference satisfaction in
  the presentation layer.
- Use the Feature 4/5 source and quality status to determine which candidates
  may appear in the reliable-result group.

## Scalability

- Feature 6 is a stateless presentation component over Feature 1/4/5 contracts;
  it introduces no database, cache, background worker, or service.
- Bound candidate page sizes and maximum See-more operations in the owner-
  approved contract.
- Let Feature 4/5 own cursor/snapshot consistency; Feature 6 treats continuation
  references as opaque.
- Record redacted page-request, replay/coalescing, and failure counts through
  the existing observability boundary. Provider billed units and cost remain
  owned by Feature 5.
- Production latency, availability, and concurrent-user SLOs are out of scope.
  Reuse demo request limits and provider-cost controls from Features 1/5/8.

## Failure matrix

| Failure | Expected behavior |
|---|---|
| Initial search source unavailable | Show a bounded error, not an empty success state |
| Nutrition field missing | Show **Unavailable**; never substitute zero |
| Image/time missing | Use placeholder or omit the optional field |
| See-more request fails | Preserve current cards and allow retry |
| Duplicate/overlapping page | Deduplicate; preserve first-seen ranking order |
| Pending source outcome | Show pending and allow status reconciliation without duplicate search |
| Selected candidate stale/unavailable | Return to results with a clear error; do not open unrelated details |
| Feature 7 detail service fails | Keep result state and offer retry |

## Open items at this planning checkpoint

- Exact page size, cursor behavior, and max See-more operations remain pending
  F6-D05/F6-D06.
- Stale snapshot/candidate retention and Feature 7 retry behavior must be
  agreed at Gate 3.

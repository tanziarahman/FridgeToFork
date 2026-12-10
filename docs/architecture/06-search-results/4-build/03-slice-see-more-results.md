# Slice 3 — See More Results

## Goal

Let users request additional local and validated web candidates while keeping
source groups, ranking, and already-visible results stable.

## Behavior

- **See more** requests the next page from the owning Feature 4/5 result
  contract using one query-level continuation; it does not rerun or rerank
  candidates in Feature 6.
- Append the page and group returned candidates under Local, **From the web**,
  or **Other possibilities** according to their upstream status.
- Preserve existing cards and source order; prevent duplicate candidate IDs.
- Show one See-more action for the ranked result stream while a continuation is
  available.
- Show an inline loading/error state for the requested section. A failed
  request leaves existing results visible and allows retry.
- Follow F6-D06's owner-approved page size, cursor/continuation, and append
  behavior.

## Files it may touch

Logical boundaries, with exact paths frozen at Gate 0:

- `src/ui/search-results/` — section-level pagination/loading/error state.
- Feature 1's existing request route/view-model only if needed to pass the
  owning source's continuation token.
- Feature 4/5 candidate-result contracts only with their owners; Feature 6
  must not change matching/ranking behavior.
- `tests/ui/search-results/` and contract/integration tests under the existing
  test layout.

No separate paging service, result database, or cache is introduced.

## Tests — errors first

1. A paging request with an expired/invalid cursor returns a bounded error and
   does not clear existing cards.
2. Repeating a cursor or receiving duplicate candidate IDs does not duplicate
   cards.
3. A page-fetch failure keeps the current list and permits retry.
4. A repeated/stalled cursor is detected as a bounded error; it cannot loop or
   consume the page limit indefinitely.
5. A late page from a superseded search generation is ignored.
6. A successful page can contain multiple sources; it appends once, then groups
   by upstream source/status while preserving rank.

## Done checklist

- [ ] F6-D06 query-level pagination behavior is approved and Feature 4/5
  continuation contracts are aligned.
- [ ] Existing candidates remain visible during load and on failure.
- [ ] Duplicate candidates are not rendered twice.
- [ ] Source grouping and upstream order are preserved.
- [ ] Focused component/contract tests pass in Docker.

## Open items before execution

- Close Gate 2 for page size, query-level cursor/continuation, and append
  behavior.
- Confirm Feature 4/5 expose compatible continuation contracts.
- Approve the Feature 6 design before implementation.

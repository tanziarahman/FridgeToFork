# Domain Model

This is a logical presentation contract, not a physical database schema or
language-specific type definition.

## Candidate display model

`ResultCandidateView` is a read-only projection of an upstream candidate:

| Field | Meaning | Rule |
|---|---|---|
| `candidate_id` | Stable identity used for selection | Required; issued by owning search module |
| `source` | `LOCAL` or `WEB` | Required; web candidates must retain validated source attribution |
| `source_url` | Original web source for display | Required for `WEB`; display-only, never a detail lookup key |
| `recipe_name` | Display title | Required for a visible card |
| `image_reference` | Validated thumbnail reference | Optional; lazy-load visible approved thumbnails; use a placeholder when absent |
| `cook_time` | Recipe cooking-time value | Optional; preserve unit/status |
| `calories` | Nutrition display value | `KNOWN` requires amount, unit, serving basis, and provenance; otherwise use `ESTIMATED` or `UNAVAILABLE` |
| `ingredient_match` | `ALL_REQUIRED`, `PARTIAL`, or unavailable/uncertain | Supplied by Feature 4/5; do not recalculate |
| `missing_required_count` | Count of missing required ingredients | Optional; only when supplied upstream |
| `quality_status` | Reliability/near-miss status | Supplied by owning search/data module |
| `display_group` | `RELIABLE` or `OTHER_POSSIBILITIES` | Explicitly assigned by Feature 4/5; Feature 6 does not infer reliability |
| `selection_handle` | Opaque server-issued selection reference | Bound to account, conversation, result set, candidate/source/snapshot, and expiry |
| `rank` | Search-module order | Preserved by Feature 6; never recomputed |

## Result page and view state

- **`SearchResultPage`:** one ordered candidate stream, one query-level
  continuation reference, a result-set identity, and source-scoped outcomes
  (results, none, pending, or unavailable). A pending source includes an opaque
  `operation_status_ref` issued by Feature 1.
- **`ResultListState`:** active search/generation identity, visible candidate
  IDs, one continuation reference and pending page operation, load state, and
  bounded error state. It retains pending status references for reconciliation.
  Source sections are derived from upstream candidate classification, not
  stored as a second candidate list. This is transient UI state; no server-side
  Feature 6 result table is introduced.
- **`CandidateSelection`:** opaque `selection_handle` submitted by the UI.
  Feature 1 resolves the authoritative candidate/source/detail reference and
  passes it to Feature 7 after reauthorizing the active conversation.
- A transient web reference exists only when source terms permit temporary
  detail use. It is opaque, short-lived, bound to account/conversation/search,
  kept out of URLs/history/referrers/logs, and does not create a durable Feature
  6 cache entry.
- Feature 4/5 classify full/partial ingredient matches with reviewed labels,
  plausible local dish matches, and validated web recipes as `RELIABLE`.
  Uncertain ingredient-role matches, weak local near-misses, and similar-dish
  suggestions are `OTHER_POSSIBILITIES`.

The initial limit and whether it applies to the combined result set or each
source group are pending F6-D05. The recommendation is three total reliable
candidates.

## Invariants

1. Feature 6 preserves the candidate order returned by Feature 4/5.
2. Candidates remain grouped/labeled by source; web items are not presented as
   local recipes.
3. Unreliable candidates never pad the initial reliable-result count.
4. `OTHER_POSSIBILITIES` never appears as confirmed reliable matches and does
   not count toward the initial limit.
5. Estimated/unavailable nutrition remains distinct from known values and
   numeric zero.
6. Feature 6 does not infer a preference match or ingredient match.
7. Page, continuation, and selection handles are scoped to the verified
   account, conversation, search operation, source, and snapshot; access is
   rechecked when used.
8. Feature 1 resolves selection handles to authoritative candidate details; the
   UI cannot choose or change source/record IDs.
9. A repeated/stalled cursor cannot loop indefinitely or issue duplicate
   expensive work; errors preserve loaded cards.
10. A late response from a superseded search generation is discarded.
11. Page append is idempotent by search generation/cursor/candidate ID and does
    not erase existing cards on error.
12. A pending/unknown source is reconciled through Feature 1's status reference;
    Feature 6 does not start a duplicate search to check status.

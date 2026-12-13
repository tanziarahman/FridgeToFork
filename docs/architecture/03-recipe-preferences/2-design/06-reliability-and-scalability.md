# Reliability and Scalability

## Consistency

- Save an accepted preference update before dispatching the search that uses it.
- Keep one authoritative current preference set per conversation.
- Apply preference edits atomically against an expected revision so concurrent
  changes cannot silently overwrite one another.
- Feature 1 owns search/request generation. Advance it for every dispatched
  search intent; accept results only when both generation and preference
  revision match. Reject stale relaxation confirmations too.
- A failed preference save must not run a search with an unsaved value.
- Coalesce rapid superseding edits where practical; external work must reuse
  existing provider idempotency, cache, quota, and budget controls.

## Failure behavior

| Failure | Required behavior |
|---|---|
| Missing, expired, or unauthorized session | Reject the operation; do not read preferences or dispatch search. |
| Conversation not owned by the session | Return a bounded authorization/not-found outcome without disclosing another conversation. |
| Invalid preference value | Identify the invalid field; retain the previously saved preference set. |
| Stale preference revision | Reject or request a refresh; do not overwrite newer state. |
| Concurrent edit or ambiguous database acknowledgement | Compare-and-swap on revision; reconcile an uncertain commit through Feature 1's idempotency/operation mechanism before retrying. |
| Preference database unavailable | Preserve the current UI state where possible; do not claim the update was saved or search with it. |
| Search fails after preference save | Keep the saved preference; mark prior results stale against the new revision and offer a search retry without replaying the preference mutation. |
| Feature 8 or search module unavailable | Preserve prior data only as explicitly stale, show a distinct retryable failure, and do not report an empty successful search. |
| Quality or nutrition status unavailable | Do not claim a strict match or soft-goal advantage; return an explicit unknown/unavailable status. |
| No qualifying candidates | Preserve filters and ask whether the user wants a specific change. |
| User declines relaxation | Keep preferences unchanged and show the no-match outcome. |
| Proposed calorie relaxation has no verified evidence | Do not suggest a numeric value; offer manual user editing or keep the current limit. |

## Search and provider behavior

- Feature 3 adds no external-provider call and no background job.
- Preference evaluation must not delay a response for nutrition enrichment. Any
  existing Feature 8 enrichment remains asynchronous and governed by its own
  quality and quota rules.
- Search results should be produced from one pinned catalogue/snapshot context
  as defined by Feature 8.
- Feature 1 advances the request generation for every search intent, including
  searches with the same preference revision, so out-of-order results cannot
  replace a newer query.
- Feature 3 does not change Feature 5 provider quotas, caching, or web-source
  policy.

## Capacity

Preference state is small and conversation-scoped. The initial design adds no
cache, queue, worker, or service. Reuse Feature 1's shared application and
database, and measure search/revision contention before proposing additional
infrastructure.

## Operational signals

After the stack is selected, define bounded metrics for preference validation
failures, stale updates, persistence errors, no-match outcomes, user-approved
relaxation, and unknown/estimated data states. Use bounded labels such as diet,
goal, or whether a calorie limit is present; do not use exact user values, raw
chat text, or other high-cardinality/sensitive content as metric labels.

# Reliability and Scalability

Kept deliberately light: this project will not go into production, so there are
no SLOs, alerting targets, or backup requirements. The rules below only prevent
wrong or misleading pages.

## Consistency

- Load the record fresh for the resolved selection; display one pinned
  snapshot (local) or one cache/transient reference (web) per page view.
- Bind the detail to the selection it resolved from; a superseded search or
  expired handle cannot open a page against newer results.
- Ingredient comparison is computed from the bound user-ingredient context at
  open time; it is not stored.

## Failure behavior

| Failure | Required behavior |
|---|---|
| Missing/expired session or foreign conversation | Reject; open nothing; return to results. |
| Stale, superseded, or expired selection/transient reference | Clear message; preserved result list; no detail page. |
| Record missing or source mismatched | Bounded error; never substitute another recipe. |
| Database unavailable | Bounded retryable error; never an empty or fabricated recipe. |
| Missing nutrition/times/servings/quantities/image | Label Unavailable or omit; never 0 or invented. |
| Substitution tool has no entry | "No substitution available" for that ingredient. |
| Related-content tool failure/empty/invalid links | Omit Learn more; core recipe unaffected. |

## Scalability

- Detail reads are single-record lookups in the shared application database.
- Related content is fetched once per detail view, capped at two per type, and
  never blocks the core page.
- No cache, worker, or background job is added; revisit only if local demo use
  shows a real need.

## Operational signals

Log only bounded error categories (selection stale, record unavailable,
tool failure). Do not log user ingredients, handles, or raw recipe text.

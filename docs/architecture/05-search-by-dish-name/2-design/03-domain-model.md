# Domain Model

This is a logical contract, not a physical database schema or a
language-specific type definition.

## Search request

`DishSearchIntent` contains:

| Field | Meaning | Rule |
|---|---|---|
| `dish_name` | User-entered recipe/dish name | Required non-empty text; bounded length to be approved |
| `preference_filters` | Optional Feature 3 constraints | Absent in the baseline; accepted only through the approved Feature 3 contract |

The Recipe-name path has no cuisine selector. Feature 2 owns path selection;
Feature 1 supplies verified session and account-owned conversation context
separately, not as user-controlled fields.

Submission metadata is separate from the dish intent:

- Feature 1's request envelope supplies the verified session, conversation,
  idempotency, and correlation metadata. Feature 5 does not define a competing
  envelope or duplicate those fields in its domain intent.

## Candidate types

- **Local candidate:** catalogue recipe ID, source snapshot version, matched
  dish-name evidence/score, source `LOCAL`, and any disclosed quality status.
- **Web extraction:** source URL, extracted dish name, ingredients, quantities,
  and instructions, plus bounded extraction status, provenance, and extraction
  quality status.
- **Source-permission decision:** application/Feature 8 policy result and
  evidence for transient display and cache reuse, recorded separately. Never
  trust a provider extraction to claim that its content may be displayed or
  stored.
- **Validated web candidate:** accepted by Feature 8's web-recipe boundary,
  tagged `WEB` / **From the web**, with cache status (`permitted` or
  `transient-only` or `unknown` until an ambiguous cache write is reconciled).
- **Similar-dish suggestion:** recipe ID/title from the local catalogue only;
  never a model-invented dish.
- **Search outcome:** local candidates, validated web candidate(s), disclosed
  local near-misses, similar local dishes, or `NO_RELIABLE_RESULT`, with
  source and error/status information. Distinguish `WEB_NO_RESULTS`,
  `WEB_PROVIDER_FAILURE`, `PENDING_UNKNOWN`, `CACHE_STATUS_UNKNOWN`, and
  `NO_RELIABLE_RESULT`; do not collapse them into one empty result.

The exact transport types and match evidence fields are set with the Feature 1,
Feature 6, and Feature 8 contracts.

## Persistence

- Feature 5 creates no new search or recipe table.
- Local recipes are read from the pinned active catalogue snapshot.
- A web recipe is stored only through Feature 8's existing web-recipe boundary
  when source permission is documented and the stricter cache-quality criteria
  pass. Otherwise it remains transient only if it passes display-quality
  criteria; incomplete/unsafe data is rejected.
- Conversation persistence follows Feature 1 and the owner decision in Feature
  2; Feature 5 does not create a separate history store.
- Retain source URL, fetch/extraction provenance, terms status, and expiry for
  permitted cache records according to the final Feature 8 policy.

## Invariants

1. Local search runs before web fallback.
2. A web fallback is triggered only if no local candidate meets the approved
   plausible-match threshold.
3. A web extraction missing required recipe fields is rejected as a recipe.
4. Local and web candidates retain distinct source labels.
5. Web content is cached only with documented permission.
6. Similar-dish suggestions are backed by actual local catalogue records.
7. A failed provider, extraction, or validation step is not reported as a
   successful empty local search.

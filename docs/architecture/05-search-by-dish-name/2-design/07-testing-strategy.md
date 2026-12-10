# Testing Strategy

Testing is planned only. No application language, test runner, command, or
Docker configuration is selected.

## Unit tests

- Trim/validate dish-name input and reject empty or over-limit requests.
- Distinguish plausible local matches, weak near-misses, and no candidates at
  the approved threshold.
- Ensure web fallback is called only when no local candidate is plausible.
- Validate required extraction fields and keep local/web/near-miss statuses
  distinct.
- Reject oversized field values, ingredient lists, aggregate extraction
  payloads, and malformed field types before rendering or storage.
- Ensure only catalogue-backed dishes can be returned as “similar” suggestions.
- Apply source-permission decisions: permitted content may be cached; unknown
  or denied permission is never cached.
- Keep display permission separate from cache permission: content with no
  display permission is rejected; content with display but no cache permission
  is transient only.
- If display is allowed but cache permission is absent, show transiently and
  verify no content write occurs; if display is disallowed, reject the content.
- Ensure uncertain/low-quality extraction cannot be cached even when source
  permission exists.
- Ensure a current permitted cache hit avoids provider invocation and concurrent
  identical misses share one provider call where the Feature 1/8 contract
  supports single-flight behavior.

## Contract and integration tests

- Feature 1 dish request/outcome contract agrees with Feature 8 local search and
  web-recipe validation contracts.
- Invalid/expired identity or foreign conversation context blocks protected
  operations.
- Local search reads one pinned active snapshot and returns provenance.
- Weak/local-no-match paths call the Feature 1 web tools only within configured
  request caps.
- Web extraction with missing URL, ingredients, quantities, or instructions is
  rejected.
- A valid extraction with no cache permission is returned transiently only if
  the approved contract permits; it is not persisted.
- A permitted extraction stores source URL, permission evidence, provenance,
  and expiry through Feature 8 only.
- Concurrent accounts and retries share provider-wide quota, concurrency, and
  cost limits; exhausted budget stops provider calls.
- Provider usage records distinguish provider/operation/billed units/pricing
  version/outcome without storing dish names or page content.
- Cache-write timeout is reconciled by the same idempotency key before the
  result is reported as cached or transient.
- A lost provider response is surfaced as pending/unknown unless the provider
  operation can be safely reconciled; blind duplicate billable retries are
  rejected.
- Web provider failure and database failure are distinguishable from no match.
- Retries use the approved idempotency mechanism and do not duplicate
  conversation turns or billable provider calls.
- Similar dishes returned after failure/no-result are actual catalogue records.

## Component tests

- Submit a dish name through the Recipe-name path; verify no cuisine control is
  shown.
- Show local candidates without web calls when at least one candidate passes
  threshold.
- Show the web-sourced tag and source attribution for validated web candidates.
- Reject an incomplete extraction and display only allowed local near-misses
  or similar candidates.
- Show no-reliable-result when neither local nor web sources provide a usable
  candidate.
- Keep progress, retry, and error state clear during provider timeouts.

## Browser end-to-end tests in Docker

1. Search a dish with a strong local match; verify no web fallback is called.
2. Search a dish with no plausible local match; verify the web provider fake is
   invoked and a validated candidate is source-tagged.
3. Return malformed/incomplete web data; verify it is rejected and not cached.
4. Repeat a dish query with a fresh permitted cache entry; verify no web-provider
   call occurs.
5. Return a valid recipe from a source that permits caching; verify permitted
   persistence metadata and reconcile an ambiguous write.
6. Return a valid recipe from a source without cache permission; verify
   transient display and no content write.
7. Simulate web timeout/rate limit, exhausted shared provider budget, and local
   database failure; verify distinct
   messages and no success-shaped empty result.
8. Simulate zero web results and verify the same local-recovery path as other
   no-usable-web outcomes.
9. Verify similar suggestions are actual catalogue records only.
10. Verify signed-in account/conversation ownership and pending/unknown retry
    behavior.

## Highest-priority error cases

1. Weak local candidate incorrectly blocks web fallback.
2. Provider or database outage is misreported as “dish not found.”
3. Incomplete/hostile web content is rendered as a usable recipe.
4. Content is cached without verified permission.
5. Model invents a source URL or similar dish absent from the catalogue.
6. Timeout retry duplicates provider spend or conversation history.

Run focused, full, and browser tests in Docker with fake providers and an
isolated test database. Exact commands are established after Gate 0.

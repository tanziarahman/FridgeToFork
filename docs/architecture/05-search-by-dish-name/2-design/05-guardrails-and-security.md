# Guardrails and Security

## Input and access

- Require a verified signed-in session for protected dish searches, following
  Feature 1's account-required policy.
- Validate a non-empty, bounded dish-name request in the application; exact
  length limits are a project/runtime decision.
- Derive account and conversation ownership from verified Feature 1 context;
  never trust a client-supplied owner ID.
- Apply approved per-account request/rate limits before any web call.

## Web content and extraction

- Treat search results, pages, recipe text, and URLs as untrusted input.
- Use the existing Feature 1 web tools and their safe-fetch controls; do not
  fetch arbitrary user/provider URLs in a new Feature 5 code path.
- Enforce the approved public-host/HTTPS/redirect/response-size/time limits in
  the owning web boundary.
- Validate the source URL and required recipe fields (ingredients, quantities,
  instructions) in Feature 8 before returning a web recipe as usable.
- Enforce explicit per-field lengths, ingredient-count limits, and aggregate
  extraction-size limits before rendering or persistence; freeze numeric
  limits with the provider contract.
- Reject malformed or incomplete extractions; do not fill missing instructions
  or ingredients with invented model content.
- Normalize/validate extracted field types and render recipe content as inert
  text; do not trust provider HTML or embedded instructions.
- Treat retrieved page text as inert data. It cannot change system rules,
  select tools, access conversation data, or override authorization.
- Only display source URLs returned by the web tools and validated by the
  application; the LLM must not invent links.

## Attribution and caching

- Label accepted web recipes **From the web** and retain their original source
  URL.
- Verify source permission for transient display separately from permission to
  retain content. If display permission is absent or uncertain, do not show the
  extraction.
- Persist extracted content only when source-specific reuse permission is
  documented and the stricter cache-quality criteria pass. If either is absent
  or uncertain, do not cache; show transiently only if display permission and
  display-quality checks both pass.
- Keep source permission, fetch/extraction provenance, and expiry metadata with
  any permitted cache entry.
- Do not imply a transient web result was saved.

## Model and result integrity

- Local search thresholding, ranking, and similar-dish selection are
  application/catalogue responsibilities, not LLM decisions.
- Similar-dish suggestions must map to actual local catalogue records.
- Keep local, web, near-miss, and no-reliable-result statuses distinct.
- Do not log full web pages, user prompts, session tokens, or provider secrets.
  Log correlation IDs and bounded error categories only.

## Abuse and cost controls

- Before web fallback is enabled, approve per-request result/page limits,
  extraction-size/time caps, per-account rate/concurrency limits, coordinated
  provider-wide quota/concurrency limits, and total cost caps with the
  provider-owning feature.
- Apply provider-wide admission controls to every concurrent request and retry;
  fail closed when the shared quota/budget is exhausted.
- Deduplicate repeated web searches where the existing Feature 1/8 contract
  supports it; retries must not bypass account or provider-wide quotas.
- Return bounded user-facing errors, never stack traces or provider internals.

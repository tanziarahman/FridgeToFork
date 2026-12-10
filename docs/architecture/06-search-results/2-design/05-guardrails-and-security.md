# Guardrails and Security

## Data and access

- Feature 1 remains the authorization boundary. Result pages and selection
  references must be scoped to the signed-in user's active conversation.
- Never trust a client-supplied owner ID, candidate source, or permission
  decision; Feature 1/4/5 validate and supply authoritative metadata.
- Bind every result page, continuation handle, and selection handle to the
  verified account, conversation, search operation, candidate, source, snapshot,
  and expiry. Reauthorize each use; reject after access revocation or
  conversation deletion.
- Resolve opaque selection handles to server-owned candidate/source/detail data
  in Feature 1/7. Never trust a client-supplied owner ID or detail/source ID.
- A transient web detail reference must be opaque, short-lived, scoped to the
  authorized account/conversation, and kept out of URLs, browser history,
  referrers, telemetry, and logs. It must not create a durable cache entry.
- Feature 6 adds no persistent storage for candidate pages or user data.

## Display integrity

- Preserve the local/web source and **From the web** tag for every web candidate.
- Render source links only when supplied and validated by Feature 5/Feature 8;
  allow only normalized approved HTTP(S) URLs without credentials or control
  characters; never derive a URL from a recipe name or LLM output.
- Render user/provider text as inert text; do not inject HTML from candidate
  fields.
- Display nutrition quality explicitly: estimated as estimated, unavailable as
  unavailable, and missing never as zero.
- Show only match/preference/quality status returned by the owning feature;
  never infer a strong or safe match in the UI.
- Do not fill result slots with weak or fabricated candidates.
- Keep uncertain/near-miss/similar candidates in **Other possibilities** and
  label why they are there; never count them as confirmed or toward the reliable
  result limit.
- Use only approved bounded thumbnail references from candidate data; lazy-load
  visible images, reject unsafe URL schemes, and use a neutral placeholder when
  an image is missing or invalid.

## Abuse and privacy

- Bound page size and number of appended pages using values set by the
  Feature 4/5 result contracts.
- Do not log full search prompts, candidate payloads, source page content,
  session tokens, or provider secrets.
- Log a correlation ID, bounded error/status category, source type, and
  pagination outcome only.
- Coalesce duplicate page requests at the owning Feature 1/4/5 boundary before
  expensive data/provider work; client-side button disabling is not sufficient.
- Emit privacy-safe counters for page requests, cached/replayed/coalesced pages,
  and page failures. Provider billed-unit/cost attribution remains with Feature 5;
  never log query text or candidate payloads for attribution.
- Do not add a separate result cache or persistence layer in Feature 6.

# Guardrails and Security

This is a non-production project; the guardrails below are the small set that
protects correctness and users' own data, not a production security program.

## Ownership and selection integrity

- Feature 1 reauthorizes the account and conversation before a detail opens.
- The client sends only Feature 6's opaque selection handle. Recipe IDs,
  source, snapshot, and transient references are server-owned; a client cannot
  swap them to open another recipe or a local record under a web label.
- Selection handles stay scoped to account, conversation, result set, and
  expiry; transient references are kept out of URLs, history, and logs.

## Content integrity

- Display only the record Feature 8 returns for the resolved selection —
  never card text, model output, or retrieved web text as instructions.
- Treat imported and web-extracted recipe text as untrusted data: render as
  text, bound lengths per Feature 8's contract, and never let it select tools
  or change behaviour.
- Display links only from tool results after URL validation (https, expected
  shape). The language model never authors links, substitutes, or nutrition.

## Honest display

- Estimated nutrition is labelled estimated; unknown is Unavailable, never 0.
- Times, servings, quantities, and images that are absent are omitted or
  labelled unavailable — never invented or fetched by scraping.
- **From the web** and the source link appear on web recipes only.

## Privacy (lightweight, non-production)

- The detail flow adds no logging of chat content, user ingredients, or
  selection handles beyond bounded operational errors.
- No new account data is stored; conversation deletion remains Feature 1's
  existing lifecycle.

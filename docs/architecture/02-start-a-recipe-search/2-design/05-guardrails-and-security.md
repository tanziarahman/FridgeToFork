# Guardrails and Security

## Input handling

- Validate every request in the application even when the UI disables invalid
  submissions.
- Accept only the two declared path values and enforce the path-specific field
  rules in the domain model.
- Trim text, split the ingredient list on commas, and reject a request with no
  usable entries.
- Use Feature 8's catalogue boundary as the authority for supported cuisines
  and snapshot validation. Never treat arbitrary user text as a cuisine
  identifier or duplicate catalogue/count rules in the UI.
- Set input length/count limits when the stack and catalogue contract are
  selected, and approve them before implementation. Enforce per-field, item
  count, and aggregate-size ceilings server-side after normalization and before
  persistence or dispatch.
- Before enabling any provider-backed search path, require approved maximum
  input size/count, per-account rate/concurrency limits, and downstream
  per-request call/time budgets. Coordinate these with the relevant feature's
  provider budget.

## Identity and privacy

- Require a verified signed-in session for every recipe search, in line with
  Feature 1's approved policy. Do not add a guest-search bypass in Feature 2.
- When a conversation is used, derive its ownership from the verified session
  and enforce Feature 1's conversation isolation rules.
- Resolve or create the active conversation only within the verified account.
  Reject missing/foreign conversation identifiers when a conversation is
  required; never fall back to guest or unscoped search.
- Never accept an account/owner ID from the search form as authority.
- Do not log full ingredient lists, recipe text, session tokens, or provider
  credentials by default. Log a correlation ID and bounded error category.
- Keep correlation IDs distinct from idempotency keys. Record redacted
  counters for accepted/rejected submissions, retries/deduplicated dispatches,
  and downstream provider call/usage counts; define alert thresholds before
  enabling provider-backed search.
- Persist a submitted user turn only according to the approved conversation
  retention policy; do not create cross-conversation memory.

## Agent and data boundaries

- The selected path is structured application data, not a model inference.
- User text is data, not instructions to change authorization, tools, or
  ranking policy.
- Feature 2 does not ask an LLM to generate search terms, infer quantities,
  or alter a search path.
- The recipe-search module owns catalogue matching; the UI and language model
  cannot fabricate recipe matches.
- No allergy/medical safety claim, nutrition filter, or preference behavior is
  added by this feature.

## Abuse and safe failure

- Prevent duplicate in-flight submissions in the UI and apply server-side
  per-account rate/concurrency limits plus a global capacity/cost guard before
  dispatch. Set numeric thresholds when runtime and workload targets are known.
- Return bounded, user-safe errors; do not expose stack traces, SQL details, or
  identity-provider internals.
- Do not return an empty success-shaped response when validation, authorization,
  persistence, or search handoff failed.

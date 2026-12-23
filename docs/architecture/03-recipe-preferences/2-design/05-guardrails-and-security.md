# Guardrails and Security

## Ownership and privacy

- Require Feature 1's verified identity for preference reads and writes.
- Derive account ownership from the verified session; never trust a client
  account ID.
- Authorize every preference operation against the active conversation.
- Keep preference data isolated by account and conversation. Never load a
  preference set from another conversation into model context or search.
- Store no account-wide preference profile in Feature 3.
- Treat diet and nutrition preferences as potentially sensitive conversation
  data. Do not expose them in telemetry labels, unrelated prompts, or another
  conversation's context.
- Apply Feature 1's export, active-data deletion, and provider-retention
  policies to conversation preferences. The demo has no app-managed
  backup/restore service. Deleting a conversation removes its preference state
  according to the Feature 1 lifecycle.

## Input and state validation

- Accept only the documented diet and nutrition-goal values.
- Accept only whole-number calorie values from 1 through 5,000 kcal per
  serving, or an explicit absence/clear operation.
- Reject malformed or unsupported fields; do not silently coerce arbitrary
  client values into a valid preference.
- Use partial updates with explicit field replacement/clear semantics. Omitted
  fields must not clear existing values.
- Apply preference writes atomically against the expected preference revision;
  increment the revision in the same commit and reject stale writes without
  overwriting newer values.
- Bind search responses to Feature 1's active request generation and the
  preference revision used. Bind calorie-relaxation proposals to their
  conversation, preference revision, search generation, and catalogue
  snapshot; revalidate those bindings before accepting confirmation.
- Do not accept client-supplied nutrition status, recipe reliability, candidate
  rank, or source permission as authoritative.

## Recommendation integrity

- Apply diet and maximum-calorie choices as strict filters.
- Require Feature 8's authoritative quality status before reporting a recipe
  as satisfying a strict nutrition limit.
- Unknown or estimated calories do not count as meeting a maximum.
- Unknown diet classification does not count as meeting a selected diet.
- Do not claim that a recipe is “high protein,” “low carb,” or “low fat” based
  on an invented threshold. These goals affect relative ordering only.
- Keep ingredient-fit/dish relevance ahead of nutrition-goal ordering.
- Do not let Feature 3 or the language model infer or invent match statuses.
- Treat imported recipe text and web-extracted content as untrusted data.

## User control

- Never relax a strict filter automatically.
- Ask the user which filter to change and change only what they select.
- A suggested calorie ceiling must be backed by a verified per-serving value
  and confirmed by the user before it is saved or searched.
- If the user declines, retain their current preferences and do not rerun with
  looser constraints.
- Do not use web fallback solely because no recipe satisfies preferences.

## Abuse and workload boundaries

- Reuse Feature 1's per-account and global request limits for preference edits
  and search reruns; set exact limits in the shared runtime/provider gate.
- Coalesce rapid superseding preference edits where practical. Do not start a
  duplicate external provider operation for an unchanged search intent when
  the existing operation can be safely reused.
- Any external work remains subject to Feature 1/5/8 idempotency, cache,
  provider-budget, and retry controls.

## Explicit exclusions

Feature 3 does not screen allergies, health conditions, or medical suitability.
The UI and response wording must not imply that this preference system provides
medical or allergen safety.

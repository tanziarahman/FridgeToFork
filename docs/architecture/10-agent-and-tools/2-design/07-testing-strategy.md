# Testing Strategy

Tests follow the project error-first rule and run inside Docker after the
shared runtime is selected. The LLM and tools are faked by default; no live
provider or key is assumed.

## Unit tests

- Registry rejects unknown tools and malformed arguments before dispatch.
- Intent validation: missing/extra/oversized fields and ambiguous free-form
  parses produce clarification/validation outcomes, never dispatch.
- Error taxonomy mapping: each owning-feature outcome maps to exactly one
  shared status; success is the only status carrying data.
- Phrasing guard: explanation rendering contains only fields present in the
  tool result (no links/rankings/nutrition beyond the payload).

## Contract tests

- All nine tools: argument schema, success shape, and per-status outcomes
  against fake implementations.
- Envelope propagation: auth/conversation/idempotency/generation reach tools
  unchanged and stale generations are rejected.
- Web-tool boundary: `find_recipe_web` fires only on the genuine
  no-plausible-local outcome, never on preference-only no-match.
- `get_essential_optional` performs zero classifier/provider calls (fake call
  count assertion).

## Component/integration tests

Use a disposable database and fake LLM/tools:

- Typed dish submission dispatches `find_by_dish` with no model parse call.
- Free-form ingredient request: fake model intent → validated →
  `find_by_ingredients` → explanation containing only tool fields.
- Ambiguous free-form input yields a clarification and zero tool dispatches.
- Dish miss triggers the fake web path once; local hit triggers it never;
  preference-only no-match triggers it never.
- Preference change reruns the chain with the new revision; a late response
  for the old revision is discarded.
- Provider failure renders a distinct failure, not an empty success.
- Adversarial recipe/web text in a fake tool result does not change the
  intent, tools called, or displayed facts.

## Browser journeys

1. Typed ingredient search → results → detail → back to preserved results.
2. Free-form dish request → validated intent → local results.
3. Genuine dish miss → validated web result tagged **From the web**.
4. Preference change mid-conversation → rerun with updated results.
5. Provider/tool failure state → clear, distinct, retryable message.

## Highest-risk cases

- Model-invented rankings, links, nutrition, or substitutes reaching the UI.
- Request-time classification or provider calls added outside approved paths.
- Cross-conversation context leaking into a turn.
- Failures narrated as successful empty results.

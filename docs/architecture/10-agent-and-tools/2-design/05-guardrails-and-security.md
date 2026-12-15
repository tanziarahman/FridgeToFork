# Guardrails and Security

Kept deliberately light for a non-production demo; the emphasis is the model
boundary and untrusted tool/web content.

## Model boundary

- The LLM can propose structured intents and explanatory text only. Every
  intent is schema-validated by the application before dispatch; every
  displayed fact traces to a `SUCCESS` tool result.
- Instruct and enforce: no ranking changes, no invented nutrition, diet,
  labels, substitutes, similar dishes, or links. Enforcement is structural
  (rendering uses tool fields), not prompt politeness.
- Typed Feature 2 submissions bypass model parsing entirely.

## Prompt and context safety

- Context sent to the model is bounded, conversation-scoped (Feature 1), and
  excludes other conversations, credentials, and raw provider payloads.
- Tool outputs, recipe text, and web content are untrusted bounded data,
  separated from system instructions. They cannot select tools, change
  arguments, or alter policy; adversarial text in a recipe or page must not
  redirect the turn.
- Model output is validated before use: intent proposals against the schema,
  explanations rendered over tool fields rather than trusted as data.

## Tool execution safety

- Arguments are allow-listed and validated per tool; unknown tools, extra
  fields, and oversized inputs are rejected without side effects.
- Authorization and conversation ownership come from Feature 1's verified
  envelope, never from model output or client-supplied IDs.
- Provider calls stay behind existing Feature 1/5 budgets, idempotency, and
  cache controls; this feature adds no direct provider access.

## Honest failure display

- Distinct outcomes (no-match, validation, provider failure, unavailable,
  stale) render distinctly. The model phrases failures as failures; it never
  converts them into empty successes or substitute answers.

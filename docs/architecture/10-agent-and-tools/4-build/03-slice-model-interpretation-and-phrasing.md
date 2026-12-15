# Slice 3 — Model Interpretation and Phrasing

**Risk:** High — this is where invented rankings, facts, or links would enter
if the boundary is only prompt-based.

**Depends on:** Slice 2 and Gate 2. Uses the fake LLM.

## Behavior

A free-form request goes to the model with bounded conversation-scoped
context. Its structured intent proposal is validated exactly like a typed
submission: valid → dispatch; ambiguous/invalid → clarification or bounded
validation error with zero dispatches. After tools return, the model phrases
an explanation built only from successful tool-result fields; failures are
phrased as failures. The page renders tool data itself — the model's text
adds no facts, ordering, or links.

## Files it may touch

- Feature 10 intent-validation and phrasing adapters; fake LLM behind the
  model-adapter contract.
- Feature 1 context builder integration (bounded, conversation-scoped).
- Contract/component tests for clarification, invention, and failure paths.

No live provider, no prompt tuning program, no real tool adapters yet.

## Tests — errors first

1. Fake model returns malformed/unknown-field intent → validation error, zero
   dispatches.
2. Ambiguous fake intent → clarification asked, zero dispatches.
3. Fake explanation containing an invented link, ranking claim, or nutrition
   value → rendering uses tool fields only; invented content does not reach
   the page as fact/link.
4. Another conversation's content in context is rejected/absent by the
   Feature 1 context builder contract test.
5. Valid free-form ingredient request → validated intent → dispatch →
   explanation using only the fake tool's fields.

## Done checklist

- [ ] Gate 2 recorded: context bounds and envelope/generation handling.
- [ ] Typed paths still make zero model calls (regression assertion).
- [ ] Clarification and validation states are user-visible and distinct.
- [ ] Focused and full Docker tests pass with the fake model.

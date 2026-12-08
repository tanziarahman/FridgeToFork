# Slice 4 — Private Chat History

**Risk:** High — conversation ownership and thread isolation are security and
privacy boundaries.

**Depends on:** Slices 1–2 and Gate 2: choose the policy for older messages
outside the finite context window and the LLM provider's data-retention/
training terms before sending real user messages to it.

## Behavior

An authenticated user can create multiple conversations, list and reopen their
own threads, and persist user/assistant messages. Conversation IDs are
authorized against the signed-in account. Context for a reply is assembled
from only the selected conversation and stays within the model's finite
budget. Use a deterministic test responder until the recipe-agent workflow is
integrated; tests must not depend on a live LLM.

## Files it may touch

- Conversation/message domain and data-access modules under
  `src/conversations/`.
- Schema migration for account-owned conversations and messages.
- Create/list/open/append application operations under
  `src/conversations/`.
- Conversation list/thread UI under the selected UI component layout.
- Thread-local context assembly module and its tests.
- Authorization, database integration, and browser tests under
  `tests/conversations/`.

Exact filenames/extensions are fixed by the stack and directory convention
approved at Gate 0.

## Tests — errors first

1. Unauthenticated requests, unknown conversation IDs, and cross-account IDs
   return safe denial/not-found behavior without exposing messages.
2. Invalid/oversized message input and database failures do not create partial
   or falsely acknowledged writes.
3. A long transcript stays within the selected context budget while the full
   history remains available to its owner.
4. Thread B's messages never appear in context assembled for thread A, and
   vice versa.
5. One user can create two conversations, reopen each, and see only its own
   persisted message history.

## Done checklist

- [ ] Context policy and provider data policy are recorded before sending real
  chat text to an LLM.
- [ ] Every query derives ownership from the verified session.
- [ ] Database constraints enforce message-to-conversation ownership.
- [ ] No cross-thread memory or user-wide chat context is introduced.
- [ ] Context-budget and cross-account tests pass in Docker.
- [ ] Recipe-agent search can later use this conversation boundary without
  changing account ownership semantics.

# Slice 5 — Delete a Conversation

**Risk:** High — destructive operation on user-owned history.

**Depends on:** Slice 4, so ownership and conversation/message persistence
rules are already enforced.

## Behavior

The owner can explicitly confirm deletion of one conversation. Its messages
and conversation-scoped data are removed from active application storage;
sibling conversations and shared recipe records remain. The UI confirms only
after the deletion succeeds.

## Files it may touch

- Owner-authorized conversation deletion operation and persistence boundary
  under `src/conversations/`.
- Conversation deletion confirmation UI.
- Conversation/message schema or migration only if required for the selected
  deletion strategy.
- Ownership, transaction, and browser tests under `tests/conversations/`.

## Tests — errors first

1. Another account cannot delete the conversation.
2. Deleting a nonexistent or already-deleted conversation returns a
   consistent result without affecting other data.
3. Database failure does not show success or leave detached messages.
4. Successful deletion removes the thread from history and future context but
   leaves sibling threads and shared recipe data unchanged.

## Done checklist

- [ ] Owner confirmation is explicit.
- [ ] Message and conversation deletion is atomic or has a documented,
  retryable consistency strategy.
- [ ] Deleted content is not returned from any cache or context path.
- [ ] The user sees success only after persisted deletion.
- [ ] Cross-account, failure, and success paths pass in Docker.

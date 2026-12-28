"""Error-first tests for Feature 1 private chat history, deletion, and export."""

from __future__ import annotations

import pytest

from fridge_to_fork.accounts import AccountService, FakeIdentityProvider
from fridge_to_fork.conversations import (
    ConversationNotFoundError,
    ConversationService,
    ConversationValidationError,
    MessageRole,
)


def _account(service: AccountService, provider: FakeIdentityProvider, email: str) -> str:
    service.register(email, "secret-pass-1")
    return service.verify_registration(email, provider.last_otp_for(email)).account_id


@pytest.fixture
def actors(isolated_database_url):
    provider = FakeIdentityProvider()
    accounts = AccountService(isolated_database_url, provider)
    conversations = ConversationService(isolated_database_url)
    return (
        _account(accounts, provider, "one@example.test"),
        _account(accounts, provider, "two@example.test"),
        conversations,
    )


def test_foreign_and_unknown_conversations_are_not_found_and_isolated(actors):
    owner, foreign, service = actors
    first = service.create(owner, "Dinner")
    second = service.create(owner, "Lunch")
    service.append_message(owner, first.conversation_id, MessageRole.USER, "thread A secret")
    service.append_message(owner, second.conversation_id, MessageRole.USER, "thread B secret")

    with pytest.raises(ConversationNotFoundError):
        service.history(foreign, first.conversation_id)
    with pytest.raises(ConversationNotFoundError):
        service.append_message(foreign, first.conversation_id, MessageRole.USER, "intrusion")
    with pytest.raises(ConversationNotFoundError):
        service.create("missing-account")
    with pytest.raises(ConversationNotFoundError):
        service.history(owner, "missing-conversation")

    assert [m.content for m in service.history(owner, first.conversation_id)] == ["thread A secret"]
    assert [m.content for m in service.history(owner, second.conversation_id)] == ["thread B secret"]
    assert len(service.list_for_account(owner)) == 2
    assert service.list_for_account(foreign) == ()


def test_invalid_messages_do_not_create_partial_writes(actors):
    owner, _, service = actors
    conversation = service.create(owner)
    with pytest.raises(ConversationValidationError):
        service.append_message(owner, conversation.conversation_id, MessageRole.USER, "   ")
    with pytest.raises(ConversationValidationError):
        service.append_message(owner, conversation.conversation_id, "bad-role", "ok")
    with pytest.raises(ConversationValidationError):
        service.append_message(
            owner, conversation.conversation_id, MessageRole.SYSTEM, "override"
        )
    with pytest.raises(ConversationValidationError):
        service.append_message(owner, conversation.conversation_id, MessageRole.USER, "x" * 9000)
    assert service.history(owner, conversation.conversation_id) == ()


def test_context_is_bounded_and_contains_only_selected_thread(actors):
    owner, _, service = actors
    a = service.create(owner, "A")
    b = service.create(owner, "B")
    for idx in range(6):
        service.append_message(owner, a.conversation_id, MessageRole.USER, f"A{idx}:" + "x" * 20)
        service.append_message(owner, b.conversation_id, MessageRole.USER, f"B{idx}:" + "y" * 20)

    context = service.build_context(owner, a.conversation_id, max_messages=3, max_chars=200)
    assert len(context) <= 3
    assert all("A" in m.content and "B" not in m.content for m in context)
    assert sum(len(m.content) for m in context) <= 200
    assert len(service.history(owner, a.conversation_id)) == 6


def test_delete_requires_confirmation_removes_only_owned_conversation(actors):
    owner, foreign, service = actors
    keep = service.create(owner, "Keep")
    drop = service.create(owner, "Drop")
    service.append_message(owner, keep.conversation_id, MessageRole.USER, "keep me")
    service.append_message(owner, drop.conversation_id, MessageRole.USER, "delete me")

    with pytest.raises(ConversationValidationError):
        service.delete_conversation(owner, drop.conversation_id, confirm=False)
    foreign_attempt = service.delete_conversation(foreign, drop.conversation_id, confirm=True)
    assert foreign_attempt.deleted is False
    assert len(service.history(owner, drop.conversation_id)) == 1

    result = service.delete_conversation(owner, drop.conversation_id, confirm=True)
    assert result.deleted is True
    with pytest.raises(ConversationNotFoundError):
        service.history(owner, drop.conversation_id)
    repeat = service.delete_conversation(owner, drop.conversation_id, confirm=True)
    assert repeat.deleted is False
    assert "absent" in repeat.message.lower()
    assert [m.content for m in service.history(owner, keep.conversation_id)] == ["keep me"]


def test_export_only_owned_data_and_empty_scope(actors):
    owner, foreign, service = actors
    conversation = service.create(owner, "Mine")
    service.append_message(
        owner,
        conversation.conversation_id,
        MessageRole.USER,
        "hello",
        {"source": "form"},
    )
    exported = service.export_history(owner, conversation_id=conversation.conversation_id)
    assert exported["account_id"] == owner
    assert exported["conversations"][0]["messages"][0]["content"] == "hello"
    with pytest.raises(ConversationNotFoundError):
        service.export_history(foreign, conversation_id=conversation.conversation_id)
    empty = service.export_history(foreign)
    assert empty["conversations"] == []

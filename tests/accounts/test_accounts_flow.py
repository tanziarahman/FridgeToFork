"""Error-first tests for Feature 1 accounts, sessions, recovery, and deletion."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import psycopg
import pytest

from fridge_to_fork.accounts import (
    AccountAuthenticationError,
    AccountService,
    AccountValidationError,
    FakeIdentityProvider,
    IdentityAuthenticationError,
    IdentityRateLimitError,
    IdentityValidationError,
    UnsupportedOperationError,
)
from fridge_to_fork.conversations import ConversationService, MessageRole
from fridge_to_fork.preferences import PreferenceService, PreferenceUpdate


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 12, 24, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kwargs) -> None:
        self.now = self.now + timedelta(**kwargs)


def _verified_account(service: AccountService, provider: FakeIdentityProvider, email: str):
    service.register(email, "secret-pass-1")
    code = provider.last_otp_for(email)
    assert code is not None
    session = service.verify_registration(email, code)
    return session


def test_unverified_account_cannot_sign_in_and_otp_failures_are_bounded(isolated_database_url):
    clock = Clock()
    provider = FakeIdentityProvider(clock=clock)
    service = AccountService(isolated_database_url, provider, clock=clock)

    service.register("Chef@Example.test", "secret-pass-1")
    assert provider.last_otp_for("chef@example.test") is not None
    with pytest.raises(IdentityAuthenticationError):
        service.sign_in("chef@example.test", "secret-pass-1")
    with pytest.raises(IdentityValidationError):
        service.verify_registration("chef@example.test", "000000")

    code = provider.last_otp_for("chef@example.test")
    session = service.verify_registration("chef@example.test", code)
    assert session.account_id.startswith("acct-")
    assert service.authenticate(session.session_token).email == "chef@example.test"

    signed_in = service.sign_in("chef@example.test", "secret-pass-1")
    assert signed_in.account_id == session.account_id
    with pytest.raises(IdentityAuthenticationError):
        service.sign_in("chef@example.test", "wrong-pass-1")


def test_otp_expiry_cooldown_and_resend_limit(isolated_database_url):
    clock = Clock()
    provider = FakeIdentityProvider(
        clock=clock,
        otp_resend_cooldown_seconds=30,
        otp_max_resends=1,
    )
    service = AccountService(isolated_database_url, provider, clock=clock)
    service.register("chef@example.test", "secret-pass-1")
    with pytest.raises(IdentityRateLimitError):
        service.resend_otp("chef@example.test")
    clock.advance(seconds=31)
    service.resend_otp("chef@example.test")
    clock.advance(seconds=31)
    with pytest.raises(IdentityRateLimitError):
        service.resend_otp("chef@example.test")
    clock.advance(minutes=20)
    with pytest.raises(IdentityValidationError):
        service.verify_registration("chef@example.test", provider.last_otp_for("chef@example.test"))


def test_session_expiry_is_enforced_and_sign_in_issues_fresh_session(isolated_database_url):
    clock = Clock()
    provider = FakeIdentityProvider(clock=clock)
    service = AccountService(isolated_database_url, provider, clock=clock)
    session = _verified_account(service, provider, "expiry@example.test")
    remaining = int((session.expires_at - clock.now).total_seconds())
    assert remaining > 1

    clock.advance(seconds=remaining - 1)
    assert service.authenticate(session.session_token).account_id == session.account_id
    clock.advance(seconds=1)
    with pytest.raises(AccountAuthenticationError):
        service.authenticate(session.session_token)

    fresh = service.sign_in("expiry@example.test", "secret-pass-1")
    assert service.authenticate(fresh.session_token).account_id == session.account_id


def test_password_reset_is_single_use_and_revokes_sessions(isolated_database_url):
    clock = Clock()
    provider = FakeIdentityProvider(clock=clock)
    service = AccountService(isolated_database_url, provider, clock=clock)
    session = _verified_account(service, provider, "chef@example.test")
    message = service.request_password_reset("missing@example.test")
    assert "If an account exists" in message.message

    service.request_password_reset("chef@example.test")
    link = provider.last_reset_link_for("chef@example.test")
    assert link is not None
    token = link.split("token=", 1)[1]
    service.reset_password(token, "new-secret-pass")
    with pytest.raises(IdentityValidationError):
        service.reset_password(token, "another-pass-1")
    with pytest.raises(AccountAuthenticationError):
        service.authenticate(session.session_token)
    service.sign_in("chef@example.test", "new-secret-pass")


def test_sign_out_change_password_and_email_change_unsupported(isolated_database_url):
    provider = FakeIdentityProvider()
    service = AccountService(isolated_database_url, provider)
    session = _verified_account(service, provider, "chef@example.test")
    with pytest.raises(IdentityAuthenticationError):
        service.change_password(session.session_token, "wrong-pass-1", "new-secret-pass")
    service.change_password(session.session_token, "secret-pass-1", "new-secret-pass", revoke_other_sessions=True)
    assert service.authenticate(session.session_token).account_id == session.account_id
    with pytest.raises(UnsupportedOperationError):
        service.attempt_email_change()
    service.sign_out(session.session_token)
    with pytest.raises(AccountAuthenticationError):
        service.authenticate(session.session_token)


def test_account_deletion_blocks_access_retries_provider_cleanup_and_preserves_restore(isolated_database_url):
    provider = FakeIdentityProvider()
    service = AccountService(isolated_database_url, provider)
    session = _verified_account(service, provider, "chef@example.test")
    other = _verified_account(service, provider, "other@example.test")
    conversations = ConversationService(isolated_database_url)
    preferences = PreferenceService(isolated_database_url)
    owned_conversation = conversations.create(session.account_id, "Owned")
    conversations.append_message(
        session.account_id,
        owned_conversation.conversation_id,
        MessageRole.USER,
        "private message",
    )
    preferences.update(
        session.account_id,
        owned_conversation.conversation_id,
        0,
        PreferenceUpdate(diet="vegetarian"),
    )
    other_conversation = conversations.create(other.account_id, "Other")
    conversations.append_message(
        other.account_id,
        other_conversation.conversation_id,
        MessageRole.USER,
        "keep me",
    )
    preferences.update(
        other.account_id,
        other_conversation.conversation_id,
        0,
        PreferenceUpdate(diet="non-vegetarian"),
    )
    with pytest.raises(AccountValidationError):
        service.delete_account(session.session_token, confirm=False)

    provider.fail_next_delete = True
    result = service.delete_account(session.session_token, confirm=True)
    assert result.completed is False
    assert result.local_data_removed is True
    assert result.provider_cleanup_pending is True
    with psycopg.connect(isolated_database_url) as conn:
        with conn.cursor() as cursor:
            for table in (
                "app_conversation",
                "app_message",
                "app_conversation_preference",
                "app_identity_mapping",
                "app_idempotency",
            ):
                cursor.execute(
                    f"SELECT COUNT(*) FROM {table} WHERE account_id = %s",
                    (session.account_id,),
                )
                assert cursor.fetchone()[0] == 0
            cursor.execute(
                "SELECT COUNT(*) FROM app_conversation WHERE account_id = %s",
                (other.account_id,),
            )
            assert cursor.fetchone()[0] == 1
            cursor.execute(
                "SELECT COUNT(*) FROM app_message WHERE account_id = %s",
                (other.account_id,),
            )
            assert cursor.fetchone()[0] == 1
            cursor.execute(
                "SELECT COUNT(*) FROM app_conversation_preference WHERE account_id = %s",
                (other.account_id,),
            )
            assert cursor.fetchone()[0] == 1
    with pytest.raises(AccountAuthenticationError):
        service.authenticate(session.session_token)
    with pytest.raises(AccountAuthenticationError):
        service.sign_in("chef@example.test", "secret-pass-1")

    retried = service.retry_deletion(result.account_id)
    assert retried.completed is True
    assert retried.provider_cleanup_pending is False
    again = service.retry_deletion(result.account_id)
    assert again.completed is True
    with pytest.raises(IdentityAuthenticationError):
        service.sign_in("chef@example.test", "secret-pass-1")

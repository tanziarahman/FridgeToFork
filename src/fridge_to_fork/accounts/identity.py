"""Deterministic fake managed identity provider for local demo and tests."""

from __future__ import annotations

import hashlib
import re
import secrets
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Callable

from .contracts import (
    FakeResetLinkDelivery,
    GenericMessageResponse,
    IdentityAuthenticationError,
    IdentityPort,
    IdentityProviderError,
    IdentitySession,
    IdentityValidationError,
    RegistrationFieldLimits,
    ResetLinkDeliveryPort,
    VerifiedIdentity,
)

_USERNAME_RE = re.compile(r"^[a-z0-9._-]+$")


@dataclass
class _Credential:
    subject: str
    username: str
    password_digest: str
    verified: bool = True
    deleted: bool = False


@dataclass
class _ResetLink:
    subject: str
    expires_at: datetime
    used: bool = False


@dataclass
class _ProviderSession:
    subject: str
    username: str
    expires_at: datetime
    revoked: bool = False


@dataclass
class _State:
    by_subject: dict[str, _Credential] = field(default_factory=dict)
    subject_by_username: dict[str, str] = field(default_factory=dict)
    reset_tokens: dict[str, _ResetLink] = field(default_factory=dict)
    sessions: dict[str, _ProviderSession] = field(default_factory=dict)
    next_subject: int = 1


class FakeIdentityProvider(IdentityPort):
    """In-memory managed identity with provider-owned passwords and sessions."""

    def __init__(
        self,
        *,
        delivery: ResetLinkDeliveryPort | None = None,
        clock: Callable[[], datetime] | None = None,
        reset_expiry_seconds: int = 900,
        session_lifetime_seconds: int = 7 * 24 * 3600,
        limits: RegistrationFieldLimits | None = None,
    ) -> None:
        self.delivery = delivery or FakeResetLinkDelivery()
        self.clock = clock or (lambda: datetime.now(UTC))
        self.reset_expiry_seconds = reset_expiry_seconds
        self.session_lifetime_seconds = session_lifetime_seconds
        self.limits = limits or RegistrationFieldLimits()
        self._state = _State()
        self.fail_next_delete = False

    # -- test inspection helpers (never called by application code) --
    def last_reset_link_for(self, username: str) -> str | None:
        messages = getattr(self.delivery, "reset_messages", [])
        normalized = self._normalize_username(username)
        for msg_username, link in reversed(messages):
            if self._normalize_username(msg_username) == normalized:
                return link
        return None

    def is_verified(self, username: str) -> bool:
        subject = self._state.subject_by_username.get(
            self._normalize_username(username)
        )
        cred = self._state.by_subject.get(subject or "")
        return bool(cred and cred.verified and not cred.deleted)

    def session_count(self, username: str) -> int:
        subject = self._state.subject_by_username.get(
            self._normalize_username(username)
        )
        if subject is None:
            return 0
        return sum(
            1
            for s in self._state.sessions.values()
            if s.subject == subject and not s.revoked and s.expires_at > self.clock()
        )

    # -- validation --
    def _normalize_username(self, username: str) -> str:
        return username.strip().casefold()

    def _validate_credentials_shape(self, username: str, password: str) -> str:
        normalized = self._normalize_username(username)
        if (
            len(normalized) < self.limits.username_min_length
            or len(normalized) > self.limits.username_max_length
            or not _USERNAME_RE.match(normalized)
        ):
            raise IdentityValidationError(
                f"Username must be {self.limits.username_min_length}-"
                f"{self.limits.username_max_length} characters using letters, "
                "numbers, dots, underscores, or hyphens."
            )
        if (
            len(password) < self.limits.password_min_length
            or len(password) > self.limits.password_max_length
        ):
            raise IdentityValidationError(
                f"Password must be {self.limits.password_min_length}-"
                f"{self.limits.password_max_length} characters."
            )
        return normalized

    def _digest(self, password: str) -> str:
        return hashlib.sha256(password.encode("utf-8")).hexdigest()

    def _new_token(self) -> str:
        return secrets.token_urlsafe(32)

    def register(self, username: str, password: str) -> IdentitySession:
        normalized = self._validate_credentials_shape(username, password)
        existing_subject = self._state.subject_by_username.get(normalized)
        existing = self._state.by_subject.get(existing_subject or "")
        if existing is not None and not existing.deleted:
            if existing.verified:
                raise IdentityValidationError(
                    "An account with this username already exists. Sign in instead."
                )
            # Legacy registrations created before code-free sign-up can be
            # completed by registering again.
            existing.password_digest = self._digest(password)
            existing.verified = True
            return self._issue_session(existing)
        subject = f"id-{self._state.next_subject:06d}"
        self._state.next_subject += 1
        cred = _Credential(
            subject=subject,
            username=normalized,
            password_digest=self._digest(password),
        )
        self._state.by_subject[subject] = cred
        self._state.subject_by_username[normalized] = subject
        return self._issue_session(cred)

    def _issue_session(self, cred: _Credential) -> IdentitySession:
        now = self.clock()
        token = self._new_token()
        expires = now + timedelta(seconds=self.session_lifetime_seconds)
        self._state.sessions[token] = _ProviderSession(
            subject=cred.subject, username=cred.username, expires_at=expires
        )
        return IdentitySession(
            subject=cred.subject,
            username=cred.username,
            session_token=token,
            expires_at=expires,
        )

    def sign_in(
        self, username: str, password: str, *, device_label: str = ""
    ) -> IdentitySession:
        normalized = self._normalize_username(username)
        subject = self._state.subject_by_username.get(normalized)
        cred = self._state.by_subject.get(subject or "")
        if (
            cred is None
            or cred.deleted
            or not cred.verified
            or not secrets.compare_digest(
                cred.password_digest, self._digest(password)
            )
        ):
            raise IdentityAuthenticationError("Invalid username or password.")
        return self._issue_session(cred)

    def validate_session(self, session_token: str) -> VerifiedIdentity:
        session = self._state.sessions.get(session_token)
        if (
            session is None
            or session.revoked
            or self.clock() >= session.expires_at
        ):
            raise IdentityAuthenticationError("Session is invalid or expired.")
        cred = self._state.by_subject.get(session.subject)
        if cred is None or cred.deleted or not cred.verified:
            raise IdentityAuthenticationError("Session is invalid or expired.")
        return VerifiedIdentity(
            subject=cred.subject, username=cred.username, verified=True
        )

    def revoke_session(self, session_token: str) -> None:
        session = self._state.sessions.get(session_token)
        if session is not None:
            session.revoked = True

    def revoke_other_sessions(self, subject: str, keep_token: str) -> int:
        count = 0
        for token, session in self._state.sessions.items():
            if (
                session.subject == subject
                and token != keep_token
                and not session.revoked
            ):
                session.revoked = True
                count += 1
        return count

    def request_password_reset(self, username: str) -> GenericMessageResponse:
        normalized = self._normalize_username(username)
        message = GenericMessageResponse(
            message=(
                "If an account exists for that username, a password reset link "
                "has been sent."
            )
        )
        subject = self._state.subject_by_username.get(normalized)
        cred = self._state.by_subject.get(subject or "")
        if cred is None or cred.deleted or not cred.verified:
            return message
        token = self._new_token()
        self._state.reset_tokens[token] = _ResetLink(
            subject=cred.subject,
            expires_at=self.clock()
            + timedelta(seconds=self.reset_expiry_seconds),
        )
        self.delivery.send_reset_link(
            cred.username, f"https://app.local/reset-password?token={token}"
        )
        return message

    def reset_password(self, reset_token: str, new_password: str) -> str:
        if (
            len(new_password) < self.limits.password_min_length
            or len(new_password) > self.limits.password_max_length
        ):
            raise IdentityValidationError(
                f"Password must be {self.limits.password_min_length}-"
                f"{self.limits.password_max_length} characters."
            )
        link = self._state.reset_tokens.get(reset_token)
        if link is None or link.used or self.clock() >= link.expires_at:
            raise IdentityValidationError("Reset link is invalid or expired.")
        cred = self._state.by_subject.get(link.subject)
        if cred is None or cred.deleted or not cred.verified:
            raise IdentityValidationError("Reset link is invalid or expired.")
        link.used = True
        cred.password_digest = self._digest(new_password)
        for session in self._state.sessions.values():
            if session.subject == cred.subject:
                session.revoked = True
        return cred.subject

    def change_password(
        self, session_token: str, current_password: str, new_password: str
    ) -> None:
        session = self._state.sessions.get(session_token)
        if (
            session is None
            or session.revoked
            or self.clock() >= session.expires_at
        ):
            raise IdentityAuthenticationError("Session is invalid or expired.")
        cred = self._state.by_subject.get(session.subject)
        if (
            cred is None
            or cred.deleted
            or not secrets.compare_digest(
                cred.password_digest, self._digest(current_password)
            )
        ):
            raise IdentityAuthenticationError("Current password is incorrect.")
        if (
            len(new_password) < self.limits.password_min_length
            or len(new_password) > self.limits.password_max_length
        ):
            raise IdentityValidationError(
                f"Password must be {self.limits.password_min_length}-"
                f"{self.limits.password_max_length} characters."
            )
        cred.password_digest = self._digest(new_password)

    def delete_identity(self, subject: str) -> None:
        if self.fail_next_delete:
            self.fail_next_delete = False
            raise IdentityProviderError("identity provider deletion unavailable")
        cred = self._state.by_subject.get(subject)
        if cred is None:
            return
        cred.deleted = True
        cred.verified = False
        for session in self._state.sessions.values():
            if session.subject == subject:
                session.revoked = True
        if self._state.subject_by_username.get(cred.username) == subject:
            self._state.subject_by_username.pop(cred.username, None)

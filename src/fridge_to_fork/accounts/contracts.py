"""Account, session, and authentication contracts."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class AccountStatus(StrEnum):
    ACTIVE = "active"
    DELETION_PENDING = "deletion_pending"
    DELETED = "deleted"


class AccountError(RuntimeError):
    """Base error for account operations with safe user-facing messages."""


class IdentityProviderError(AccountError):
    """Provider outage or delivery failure that must fail closed."""


class IdentityValidationError(AccountError):
    """Invalid username, password, or reset token."""


class IdentityAuthenticationError(AccountError):
    """Invalid credentials or invalid/expired/revoked session."""


class AccountValidationError(AccountError):
    pass


class AccountAuthenticationError(AccountError):
    pass


class UnsupportedOperationError(AccountError):
    pass


class SessionResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    account_id: str
    subject: str
    username: str
    session_token: str
    expires_at: datetime


class AccountContext(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    account_id: str
    subject: str
    username: str
    session_token: str


class GenericMessageResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    message: str


class DeletionResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    account_id: str
    completed: bool
    local_data_removed: bool
    provider_cleanup_pending: bool
    message: str


class IdentitySession(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    subject: str
    username: str
    session_token: str
    expires_at: datetime


class VerifiedIdentity(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    subject: str
    username: str
    verified: bool = True


class ResetLinkDeliveryPort:
    """Reset-link delivery boundary owned by the fake identity provider."""

    def send_reset_link(self, username: str, reset_link: str) -> None:
        raise NotImplementedError  # pragma: no cover - protocol


class FakeResetLinkDelivery(ResetLinkDeliveryPort):
    def __init__(self) -> None:
        self.reset_messages: list[tuple[str, str]] = []
        self.fail_reset_next = False

    def send_reset_link(self, username: str, reset_link: str) -> None:
        if self.fail_reset_next:
            self.fail_reset_next = False
            raise IdentityProviderError("reset link delivery unavailable")
        self.reset_messages.append((username, reset_link))


class IdentityPort:
    """Managed-identity boundary. The application never stores passwords."""

    def register(self, username: str, password: str) -> IdentitySession:
        raise NotImplementedError  # pragma: no cover - protocol

    def sign_in(
        self, username: str, password: str, *, device_label: str = ""
    ) -> IdentitySession:
        raise NotImplementedError  # pragma: no cover - protocol

    def validate_session(self, session_token: str) -> VerifiedIdentity:
        raise NotImplementedError  # pragma: no cover - protocol

    def revoke_session(self, session_token: str) -> None:
        raise NotImplementedError  # pragma: no cover - protocol

    def revoke_other_sessions(self, subject: str, keep_token: str) -> int:
        raise NotImplementedError  # pragma: no cover - protocol

    def request_password_reset(self, username: str) -> GenericMessageResponse:
        raise NotImplementedError  # pragma: no cover - protocol

    def reset_password(self, reset_token: str, new_password: str) -> str:
        raise NotImplementedError  # pragma: no cover - protocol

    def change_password(
        self, session_token: str, current_password: str, new_password: str
    ) -> None:
        raise NotImplementedError  # pragma: no cover - protocol

    def delete_identity(self, subject: str) -> None:
        raise NotImplementedError  # pragma: no cover - protocol


class RegistrationFieldLimits(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    username_min_length: int = Field(default=3, ge=1)
    username_max_length: int = Field(default=32, ge=3)
    password_min_length: int = Field(default=8, ge=1)
    password_max_length: int = Field(default=128, ge=8)

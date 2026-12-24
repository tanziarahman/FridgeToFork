"""Account, verification, session, and authentication contracts."""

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
    """Invalid email, password, OTP, or reset token."""


class IdentityAuthenticationError(AccountError):
    """Invalid credentials or invalid/expired/revoked session."""


class IdentityRateLimitError(AccountError):
    """Bounded OTP resend or abuse throttle reached."""


class AccountValidationError(AccountError):
    pass


class AccountAuthenticationError(AccountError):
    pass


class UnsupportedOperationError(AccountError):
    pass


class RegistrationResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    verification_required: bool = True
    message: str = (
        "If this email can be registered, a verification code has been sent."
    )


class SessionResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    account_id: str
    subject: str
    email: str
    session_token: str
    expires_at: datetime


class AccountContext(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    account_id: str
    subject: str
    email: str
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
    email: str
    session_token: str
    expires_at: datetime


class VerifiedIdentity(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    subject: str
    email: str
    verified: bool = True


class EmailDeliveryPort:
    """Delivery boundary owned by the fake identity provider in local demos."""

    def send_otp(self, email: str, code: str) -> None:  # pragma: no cover - protocol
        raise NotImplementedError

    def send_reset_link(self, email: str, reset_link: str) -> None:
        raise NotImplementedError  # pragma: no cover - protocol


class FakeEmailDelivery(EmailDeliveryPort):
    def __init__(self) -> None:
        self.otp_messages: list[tuple[str, str]] = []
        self.reset_messages: list[tuple[str, str]] = []
        self.fail_next = False
        self.fail_reset_next = False

    def send_otp(self, email: str, code: str) -> None:
        if self.fail_next:
            self.fail_next = False
            raise IdentityProviderError("email delivery unavailable")
        self.otp_messages.append((email, code))

    def send_reset_link(self, email: str, reset_link: str) -> None:
        if self.fail_reset_next:
            self.fail_reset_next = False
            raise IdentityProviderError("email delivery unavailable")
        self.reset_messages.append((email, reset_link))


class IdentityPort:
    """Managed-identity boundary. The application never stores passwords or OTPs."""

    def register(self, email: str, password: str) -> RegistrationResponse:
        raise NotImplementedError  # pragma: no cover - protocol

    def resend_otp(self, email: str) -> RegistrationResponse:
        raise NotImplementedError  # pragma: no cover - protocol

    def verify_otp(self, email: str, code: str) -> IdentitySession:
        raise NotImplementedError  # pragma: no cover - protocol

    def sign_in(
        self, email: str, password: str, *, device_label: str = ""
    ) -> IdentitySession:
        raise NotImplementedError  # pragma: no cover - protocol

    def validate_session(self, session_token: str) -> VerifiedIdentity:
        raise NotImplementedError  # pragma: no cover - protocol

    def revoke_session(self, session_token: str) -> None:
        raise NotImplementedError  # pragma: no cover - protocol

    def revoke_other_sessions(self, subject: str, keep_token: str) -> int:
        raise NotImplementedError  # pragma: no cover - protocol

    def request_password_reset(self, email: str) -> GenericMessageResponse:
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

    email_max_length: int = Field(default=254, ge=3)
    password_min_length: int = Field(default=8, ge=1)
    password_max_length: int = Field(default=128, ge=8)

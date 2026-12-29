"""Feature 1 account and access boundary."""

from .contracts import (
    AccountAuthenticationError,
    AccountContext,
    AccountError,
    AccountStatus,
    AccountValidationError,
    DeletionResult,
    GenericMessageResponse,
    IdentityAuthenticationError,
    IdentityPort,
    IdentityProviderError,
    IdentityValidationError,
    SessionResponse,
    UnsupportedOperationError,
)
from .identity import FakeIdentityProvider
from .service import AccountService, AccountStorageError

__all__ = [
    "AccountAuthenticationError",
    "AccountContext",
    "AccountError",
    "AccountService",
    "AccountStatus",
    "AccountStorageError",
    "AccountValidationError",
    "DeletionResult",
    "FakeIdentityProvider",
    "GenericMessageResponse",
    "IdentityAuthenticationError",
    "IdentityPort",
    "IdentityProviderError",
    "IdentityValidationError",
    "SessionResponse",
    "UnsupportedOperationError",
]

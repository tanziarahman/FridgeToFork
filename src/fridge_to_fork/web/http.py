"""Shared HTTP helpers for auth cookies, errors, and response payloads."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException, Request, Response

from ..accounts.contracts import (
    AccountAuthenticationError,
    AccountContext,
    AccountError,
    AccountValidationError,
    IdentityAuthenticationError,
    IdentityProviderError,
    IdentityRateLimitError,
    IdentityValidationError,
    SessionResponse,
    UnsupportedOperationError,
)
from ..accounts.service import AccountStorageError
from ..conversations.service import (
    ConversationNotFoundError,
    ConversationStorageError,
    ConversationView,
)
from .container import WebServices

SESSION_COOKIE = "ftf_session"


def get_services(request: Request) -> WebServices:
    return request.app.state.services


def dump(model: Any) -> Any:
    if hasattr(model, "model_dump"):
        return model.model_dump(mode="json")
    return model


def attach_session_cookie(
    response: Response, session: SessionResponse, services: WebServices
) -> None:
    remaining = (session.expires_at - datetime.now(UTC)).total_seconds()
    response.set_cookie(
        key=SESSION_COOKIE,
        value=session.session_token,
        max_age=max(1, int(remaining)),
        httponly=True,
        samesite="lax",
        secure=services.settings.app_env == "production",
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/")


def session_token_and_account(request: Request) -> tuple[str, AccountContext]:
    services = get_services(request)
    token = request.cookies.get(SESSION_COOKIE, "")
    if not token.strip():
        raise HTTPException(status_code=401, detail="Sign in required.")
    try:
        context = services.accounts.authenticate(token)
    except (AccountAuthenticationError, IdentityAuthenticationError) as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail="Unable to verify session right now."
        ) from exc
    return token, context


def raise_account_http(exc: Exception) -> None:
    if isinstance(exc, HTTPException):
        raise exc
    if isinstance(
        exc,
        (
            AccountValidationError,
            IdentityValidationError,
            UnsupportedOperationError,
        ),
    ):
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if isinstance(
        exc, (AccountAuthenticationError, IdentityAuthenticationError)
    ):
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    if isinstance(exc, IdentityRateLimitError):
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    if isinstance(exc, (AccountStorageError, IdentityProviderError, AccountError)):
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    raise exc


def require_owned_conversation(
    services: WebServices, account_id: str, conversation_id: str
) -> ConversationView:
    try:
        return services.conversations.get(account_id, conversation_id)
    except ConversationNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Conversation not found.") from exc
    except ConversationStorageError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


def dev_otp(services: WebServices, email: str) -> str | None:
    if not services.dev_inbox_enabled:
        return None
    helper = getattr(services.identity, "last_otp_for", None)
    return helper(email) if callable(helper) else None


def dev_reset_token(services: WebServices, email: str) -> str | None:
    if not services.dev_inbox_enabled:
        return None
    helper = getattr(services.identity, "last_reset_link_for", None)
    if not callable(helper):
        return None
    link = helper(email)
    if not link or "token=" not in link:
        return None
    return link.split("token=", 1)[1].split("&", 1)[0]

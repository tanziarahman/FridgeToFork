"""Authentication, verification, recovery, and account HTTP routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response

from ..accounts.contracts import AccountContext, SessionResponse
from .http import (
    attach_session_cookie,
    clear_session_cookie,
    dev_otp,
    dev_reset_token,
    dump,
    get_services,
    raise_account_http,
    session_token_and_account,
)
from .schemas import (
    ChangePasswordBody,
    DeleteAccountBody,
    EmailBody,
    RegisterBody,
    ResetConfirmBody,
    RetryDeletionBody,
    SignInBody,
    VerifyBody,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _session_payload(session: SessionResponse) -> dict:
    return {
        "account_id": session.account_id,
        "email": session.email,
        "expires_at": session.expires_at.isoformat(),
    }


@router.post("/register")
def register(body: RegisterBody, request: Request) -> dict:
    services = get_services(request)
    try:
        result = services.accounts.register(body.email, body.password)
    except Exception as exc:
        raise_account_http(exc)
    payload = {
        "message": result.message,
        "verification_required": result.verification_required,
    }
    code = dev_otp(services, body.email)
    if code:
        payload["dev_otp"] = code
    return payload


@router.post("/resend-otp")
def resend_otp(body: EmailBody, request: Request) -> dict:
    services = get_services(request)
    try:
        result = services.accounts.resend_otp(body.email)
    except Exception as exc:
        raise_account_http(exc)
    payload = {
        "message": result.message,
        "verification_required": result.verification_required,
    }
    code = dev_otp(services, body.email)
    if code:
        payload["dev_otp"] = code
    return payload


@router.post("/verify")
def verify(body: VerifyBody, request: Request, response: Response) -> dict:
    services = get_services(request)
    try:
        session = services.accounts.verify_registration(body.email, body.code)
    except Exception as exc:
        raise_account_http(exc)
    attach_session_cookie(response, session, services)
    return {"account": _session_payload(session)}


@router.post("/sign-in")
def sign_in(body: SignInBody, request: Request, response: Response) -> dict:
    services = get_services(request)
    try:
        session = services.accounts.sign_in(body.email, body.password)
    except Exception as exc:
        raise_account_http(exc)
    attach_session_cookie(response, session, services)
    return {"account": _session_payload(session)}


@router.post("/sign-out")
def sign_out(request: Request, response: Response) -> dict:
    services = get_services(request)
    token = request.cookies.get("ftf_session", "")
    try:
        if token.strip():
            services.accounts.sign_out(token)
    except Exception:
        pass
    clear_session_cookie(response)
    return {"message": "Signed out."}


@router.get("/me")
def me(
    auth: tuple[str, AccountContext] = Depends(session_token_and_account),
) -> dict:
    _token, context = auth
    return {"account": {"account_id": context.account_id, "email": context.email}}


@router.post("/password-reset/request")
def request_password_reset(body: EmailBody, request: Request) -> dict:
    services = get_services(request)
    try:
        result = services.accounts.request_password_reset(body.email)
    except Exception as exc:
        raise_account_http(exc)
    payload = {"message": result.message}
    token = dev_reset_token(services, body.email)
    if token:
        payload["dev_reset_token"] = token
    return payload


@router.post("/password-reset/confirm")
def confirm_password_reset(
    body: ResetConfirmBody, request: Request, response: Response
) -> dict:
    services = get_services(request)
    try:
        result = services.accounts.reset_password(body.token, body.new_password)
    except Exception as exc:
        raise_account_http(exc)
    clear_session_cookie(response)
    return {"message": result.message}


@router.post("/change-password")
def change_password(
    body: ChangePasswordBody,
    request: Request,
    auth: tuple[str, AccountContext] = Depends(session_token_and_account),
) -> dict:
    services = get_services(request)
    token, _context = auth
    try:
        result = services.accounts.change_password(
            token,
            body.current_password,
            body.new_password,
            revoke_other_sessions=body.revoke_other_sessions,
        )
    except Exception as exc:
        raise_account_http(exc)
    return {"message": result.message}


@router.post("/account/delete")
def delete_account(
    body: DeleteAccountBody,
    request: Request,
    response: Response,
    auth: tuple[str, AccountContext] = Depends(session_token_and_account),
) -> dict:
    services = get_services(request)
    token, _context = auth
    try:
        result = services.accounts.delete_account(token, confirm=body.confirm)
    except Exception as exc:
        raise_account_http(exc)
    clear_session_cookie(response)
    return {"result": dump(result)}


@router.post("/account/deletion/retry")
def retry_deletion(body: RetryDeletionBody, request: Request) -> dict:
    services = get_services(request)
    try:
        result = services.accounts.retry_deletion(body.account_id)
    except Exception as exc:
        raise_account_http(exc)
    return {"result": dump(result)}

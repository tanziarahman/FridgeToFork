"""Database-backed persistence wrapper for the local demo identity provider."""

from __future__ import annotations

import json
import threading
from datetime import datetime
from typing import Any

import psycopg

from ..accounts.contracts import IdentityProviderError
from ..accounts.identity import (
    FakeIdentityProvider,
    _Credential,
    _ProviderSession,
    _ResetLink,
    _State,
)

_CREATE_STATE_TABLE = """
CREATE TABLE IF NOT EXISTS app_demo_identity_state (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    payload JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _datetime(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    return datetime.fromisoformat(value)


def _state_to_dict(state: _State) -> dict[str, Any]:
    return {
        "by_subject": {
            subject: {
                "subject": cred.subject,
                "email": cred.email,
                "password_digest": cred.password_digest,
                "verified": cred.verified,
                "deleted": cred.deleted,
                "otp_code": cred.otp_code,
                "otp_expires_at": _iso(cred.otp_expires_at),
                "otp_sent_at": _iso(cred.otp_sent_at),
                "otp_resend_count": cred.otp_resend_count,
            }
            for subject, cred in state.by_subject.items()
        },
        "subject_by_email": dict(state.subject_by_email),
        "reset_tokens": {
            token: {
                "subject": link.subject,
                "expires_at": _iso(link.expires_at),
                "used": link.used,
            }
            for token, link in state.reset_tokens.items()
        },
        "sessions": {
            token: {
                "subject": session.subject,
                "email": session.email,
                "expires_at": _iso(session.expires_at),
                "revoked": session.revoked,
            }
            for token, session in state.sessions.items()
        },
        "next_subject": state.next_subject,
    }


def _state_from_dict(payload: dict[str, Any]) -> _State:
    state = _State()
    for subject, row in (payload.get("by_subject") or {}).items():
        state.by_subject[str(subject)] = _Credential(
            subject=str(row["subject"]),
            email=str(row["email"]),
            password_digest=str(row["password_digest"]),
            verified=bool(row.get("verified")),
            deleted=bool(row.get("deleted")),
            otp_code=row.get("otp_code"),
            otp_expires_at=_datetime(row.get("otp_expires_at")),
            otp_sent_at=_datetime(row.get("otp_sent_at")),
            otp_resend_count=int(row.get("otp_resend_count") or 0),
        )
    state.subject_by_email = {
        str(email): str(subject)
        for email, subject in (payload.get("subject_by_email") or {}).items()
    }
    for token, row in (payload.get("reset_tokens") or {}).items():
        expires = _datetime(row.get("expires_at"))
        if expires is None:
            continue
        state.reset_tokens[str(token)] = _ResetLink(
            subject=str(row["subject"]),
            expires_at=expires,
            used=bool(row.get("used")),
        )
    for token, row in (payload.get("sessions") or {}).items():
        expires = _datetime(row.get("expires_at"))
        if expires is None:
            continue
        state.sessions[str(token)] = _ProviderSession(
            subject=str(row["subject"]),
            email=str(row["email"]),
            expires_at=expires,
            revoked=bool(row.get("revoked")),
        )
    state.next_subject = int(payload.get("next_subject") or 1)
    return state


class PersistentFakeIdentityProvider(FakeIdentityProvider):
    """Local demo identity whose state survives restarts with the app database."""

    def __init__(self, database_url: str, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._store_url = database_url
        self._loaded = False
        self._lock = threading.RLock()

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        try:
            with psycopg.connect(self._store_url, connect_timeout=5) as conn:
                with conn.cursor() as cursor:
                    cursor.execute(_CREATE_STATE_TABLE)
                    cursor.execute(
                        "SELECT payload FROM app_demo_identity_state WHERE id = 1"
                    )
                    row = cursor.fetchone()
                conn.commit()
        except psycopg.Error as exc:
            raise IdentityProviderError(
                "Local identity storage is temporarily unavailable."
            ) from exc
        if row is not None and isinstance(row[0], dict):
            self._state = _state_from_dict(row[0])
        else:
            self._state = _State()
        self._loaded = True

    def _persist(self) -> None:
        payload = _state_to_dict(self._state)
        try:
            with psycopg.connect(self._store_url, connect_timeout=5) as conn:
                with conn.cursor() as cursor:
                    cursor.execute(_CREATE_STATE_TABLE)
                    cursor.execute(
                        """
                        INSERT INTO app_demo_identity_state (id, payload, updated_at)
                        VALUES (1, %s::jsonb, CURRENT_TIMESTAMP)
                        ON CONFLICT (id) DO UPDATE SET
                            payload = EXCLUDED.payload,
                            updated_at = CURRENT_TIMESTAMP
                        """,
                        (json.dumps(payload),),
                    )
                conn.commit()
        except psycopg.Error as exc:
            # Drop the in-memory copy so the next call reloads the last
            # durably persisted state instead of serving unsaved mutations.
            self._loaded = False
            raise IdentityProviderError(
                "Local identity storage is temporarily unavailable."
            ) from exc

    # -- persisted mutations --
    def register(self, email: str, password: str):
        with self._lock:
            self._ensure_loaded()
            result = super().register(email, password)
            self._persist()
            return result

    def resend_otp(self, email: str):
        with self._lock:
            self._ensure_loaded()
            result = super().resend_otp(email)
            self._persist()
            return result

    def verify_otp(self, email: str, code: str):
        with self._lock:
            self._ensure_loaded()
            result = super().verify_otp(email, code)
            self._persist()
            return result

    def sign_in(self, email: str, password: str, *, device_label: str = ""):
        with self._lock:
            self._ensure_loaded()
            result = super().sign_in(email, password, device_label=device_label)
            self._persist()
            return result

    def revoke_session(self, session_token: str) -> None:
        with self._lock:
            self._ensure_loaded()
            super().revoke_session(session_token)
            self._persist()

    def revoke_other_sessions(self, subject: str, keep_token: str) -> int:
        with self._lock:
            self._ensure_loaded()
            count = super().revoke_other_sessions(subject, keep_token)
            self._persist()
            return count

    def request_password_reset(self, email: str):
        with self._lock:
            self._ensure_loaded()
            result = super().request_password_reset(email)
            self._persist()
            return result

    def reset_password(self, reset_token: str, new_password: str) -> str:
        with self._lock:
            self._ensure_loaded()
            subject = super().reset_password(reset_token, new_password)
            self._persist()
            return subject

    def change_password(
        self, session_token: str, current_password: str, new_password: str
    ) -> None:
        with self._lock:
            self._ensure_loaded()
            super().change_password(session_token, current_password, new_password)
            self._persist()

    def delete_identity(self, subject: str) -> None:
        with self._lock:
            self._ensure_loaded()
            super().delete_identity(subject)
            self._persist()

    # -- read helpers used only by the local demo inbox --
    def validate_session(self, session_token: str):
        with self._lock:
            self._ensure_loaded()
            return super().validate_session(session_token)

    def last_otp_for(self, email: str) -> str | None:
        with self._lock:
            self._ensure_loaded()
            return super().last_otp_for(email)

    def last_reset_link_for(self, email: str) -> str | None:
        with self._lock:
            self._ensure_loaded()
            return super().last_reset_link_for(email)

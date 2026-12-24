"""Account mapping, local sessions, recovery, and permanent deletion service."""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime

import psycopg
from psycopg.rows import dict_row

from ..app_schema import ensure_app_schema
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
    IdentityRateLimitError,
    IdentityValidationError,
    RegistrationResponse,
    SessionResponse,
    UnsupportedOperationError,
)


class AccountStorageError(AccountError):
    """Database failure during an account operation; never masked as success."""


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class AccountService:
    def __init__(
        self,
        database_url: str,
        identity: IdentityPort,
        *,
        clock=None,
    ) -> None:
        self._database_url = database_url
        self._identity = identity
        self._clock = clock or (lambda: datetime.now(UTC))

    # -- registration / verification --
    def register(self, email: str, password: str) -> RegistrationResponse:
        try:
            return self._identity.register(email, password)
        except (IdentityValidationError, IdentityRateLimitError):
            raise
        except IdentityProviderError as exc:
            raise AccountError(
                "Registration is temporarily unavailable. Please try again."
            ) from exc

    def resend_otp(self, email: str) -> RegistrationResponse:
        try:
            return self._identity.resend_otp(email)
        except IdentityRateLimitError:
            raise
        except IdentityProviderError as exc:
            raise AccountError(
                "Verification email is temporarily unavailable. Please try again."
            ) from exc

    def verify_registration(self, email: str, code: str) -> SessionResponse:
        try:
            identity_session = self._identity.verify_otp(email, code)
        except (IdentityValidationError, IdentityProviderError):
            raise
        normalized_email = identity_session.email.strip().casefold()
        now = self._clock()
        account_id = f"acct-{uuid.uuid4().hex[:16]}"
        token_hash = _hash_token(identity_session.session_token)
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor(row_factory=dict_row) as cursor:
                    cursor.execute(
                        """
                        SELECT account_id, status
                        FROM app_account
                        WHERE subject = %s OR (
                            lower(verified_email) = %s AND status <> 'deleted'
                        )
                        """,
                        (identity_session.subject, normalized_email),
                    )
                    existing = cursor.fetchone()
                    if existing is not None:
                        account_id = str(existing["account_id"])
                        cursor.execute(
                            """
                            UPDATE app_account
                            SET subject = %s, verified = TRUE, status = 'active',
                                updated_at = %s
                            WHERE account_id = %s
                            """,
                            (identity_session.subject, now, account_id),
                        )
                    else:
                        cursor.execute(
                            """
                            INSERT INTO app_account (
                                account_id, subject, verified_email, verified,
                                status, created_at, updated_at
                            ) VALUES (%s, %s, %s, TRUE, 'active', %s, %s)
                            """,
                            (
                                account_id,
                                identity_session.subject,
                                normalized_email,
                                now,
                                now,
                            ),
                        )
                    cursor.execute(
                        """
                        INSERT INTO app_identity_mapping (
                            subject, account_id, email, verified, status,
                            created_at, updated_at
                        ) VALUES (%s, %s, %s, TRUE, 'active', %s, %s)
                        ON CONFLICT (subject) DO UPDATE SET
                            account_id = EXCLUDED.account_id,
                            email = EXCLUDED.email,
                            verified = TRUE,
                            status = 'active',
                            updated_at = EXCLUDED.updated_at
                        """,
                        (
                            identity_session.subject,
                            account_id,
                            normalized_email,
                            now,
                            now,
                        ),
                    )
                    self._insert_session(
                        cursor,
                        account_id=account_id,
                        subject=identity_session.subject,
                        token_hash=token_hash,
                        device_label="",
                        now=now,
                        expires_at=identity_session.expires_at,
                    )
                conn.commit()
        except psycopg.Error as exc:
            raise AccountStorageError(
                "Unable to store verified account right now."
            ) from exc
        return SessionResponse(
            account_id=account_id,
            subject=identity_session.subject,
            email=normalized_email,
            session_token=identity_session.session_token,
            expires_at=identity_session.expires_at,
        )

    def _insert_session(
        self,
        cursor,
        *,
        account_id: str,
        subject: str,
        token_hash: str,
        device_label: str,
        now: datetime,
        expires_at: datetime,
    ) -> None:
        cursor.execute(
            """
            INSERT INTO app_session (
                session_hash, account_id, subject, device_label,
                created_at, expires_at
            ) VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                token_hash,
                account_id,
                subject,
                device_label[:80],
                now,
                expires_at,
            ),
        )

    # -- sign in / sessions --
    def sign_in(
        self, email: str, password: str, *, device_label: str = ""
    ) -> SessionResponse:
        try:
            identity_session = self._identity.sign_in(
                email, password, device_label=device_label
            )
        except (IdentityAuthenticationError, IdentityValidationError):
            raise
        except IdentityProviderError as exc:
            raise AccountError(
                "Sign-in is temporarily unavailable. Please try again."
            ) from exc
        now = self._clock()
        token_hash = _hash_token(identity_session.session_token)
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor(row_factory=dict_row) as cursor:
                    cursor.execute(
                        """
                        SELECT m.account_id, a.status, a.verified
                        FROM app_identity_mapping m
                        JOIN app_account a ON a.account_id = m.account_id
                        WHERE m.subject = %s AND m.status = 'active'
                        """,
                        (identity_session.subject,),
                    )
                    mapping = cursor.fetchone()
                    if (
                        mapping is None
                        or not mapping["verified"]
                        or mapping["status"] != AccountStatus.ACTIVE.value
                    ):
                        raise AccountAuthenticationError(
                            "Unable to sign in with those credentials."
                        )
                    account_id = str(mapping["account_id"])
                    self._insert_session(
                        cursor,
                        account_id=account_id,
                        subject=identity_session.subject,
                        token_hash=token_hash,
                        device_label=device_label,
                        now=now,
                        expires_at=identity_session.expires_at,
                    )
                conn.commit()
        except psycopg.Error as exc:
            raise AccountStorageError("Unable to start session right now.") from exc
        return SessionResponse(
            account_id=account_id,
            subject=identity_session.subject,
            email=identity_session.email,
            session_token=identity_session.session_token,
            expires_at=identity_session.expires_at,
        )

    def authenticate(self, session_token: str) -> AccountContext:
        if not session_token or not session_token.strip():
            raise AccountAuthenticationError("Sign-in required.")
        token_hash = _hash_token(session_token)
        now = self._clock()
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor(row_factory=dict_row) as cursor:
                    cursor.execute(
                        """
                        SELECT s.account_id, s.subject, s.expires_at, s.revoked_at,
                               a.status, a.verified, a.verified_email
                        FROM app_session s
                        JOIN app_account a ON a.account_id = s.account_id
                        WHERE s.session_hash = %s
                        """,
                        (token_hash,),
                    )
                    row = cursor.fetchone()
        except psycopg.Error as exc:
            raise AccountAuthenticationError(
                "Unable to verify session right now."
            ) from exc
        if (
            row is None
            or row["revoked_at"] is not None
            or now >= row["expires_at"]
            or not row["verified"]
            or row["status"] != AccountStatus.ACTIVE.value
        ):
            raise AccountAuthenticationError("Session is invalid or expired.")
        try:
            verified = self._identity.validate_session(session_token)
        except IdentityAuthenticationError as exc:
            raise AccountAuthenticationError(
                "Session is invalid or expired."
            ) from exc
        except IdentityProviderError as exc:
            raise AccountAuthenticationError(
                "Unable to verify session right now."
            ) from exc
        if (
            verified.subject != row["subject"]
            or not verified.verified
            or verified.email.casefold() != str(row["verified_email"]).casefold()
        ):
            raise AccountAuthenticationError("Session is invalid or expired.")
        return AccountContext(
            account_id=str(row["account_id"]),
            subject=str(row["subject"]),
            email=str(row["verified_email"]),
            session_token=session_token,
        )

    def sign_out(self, session_token: str) -> GenericMessageResponse:
        token_hash = _hash_token(session_token)
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor() as cursor:
                    cursor.execute(
                        """
                        UPDATE app_session SET revoked_at = %s
                        WHERE session_hash = %s AND revoked_at IS NULL
                        """,
                        (self._clock(), token_hash),
                    )
                conn.commit()
        except psycopg.Error as exc:
            raise AccountStorageError("Unable to sign out right now.") from exc
        try:
            self._identity.revoke_session(session_token)
        except IdentityProviderError:
            pass
        return GenericMessageResponse(message="Signed out.")

    # -- recovery / password change --
    def request_password_reset(self, email: str) -> GenericMessageResponse:
        try:
            return self._identity.request_password_reset(email)
        except IdentityProviderError as exc:
            raise AccountError(
                "Password reset email is temporarily unavailable. Please try again."
            ) from exc

    def reset_password(
        self, reset_token: str, new_password: str
    ) -> GenericMessageResponse:
        subject = self._identity.reset_password(reset_token, new_password)
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor() as cursor:
                    cursor.execute(
                        """
                        UPDATE app_session SET revoked_at = %s
                        WHERE subject = %s AND revoked_at IS NULL
                        """,
                        (self._clock(), subject),
                    )
                conn.commit()
        except psycopg.Error as exc:
            raise AccountStorageError(
                "Password changed but session revocation failed; please retry."
            ) from exc
        return GenericMessageResponse(
            message="Password updated. Please sign in again."
        )

    def change_password(
        self,
        session_token: str,
        current_password: str,
        new_password: str,
        *,
        revoke_other_sessions: bool = False,
    ) -> GenericMessageResponse:
        context = self.authenticate(session_token)
        try:
            self._identity.change_password(
                session_token, current_password, new_password
            )
        except (IdentityAuthenticationError, IdentityValidationError):
            raise
        except IdentityProviderError as exc:
            raise AccountError("Unable to change password right now.") from exc
        if revoke_other_sessions:
            try:
                self._identity.revoke_other_sessions(
                    context.subject, keep_token=session_token
                )
                with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                    ensure_app_schema(conn)
                    with conn.cursor() as cursor:
                        cursor.execute(
                            """
                            UPDATE app_session SET revoked_at = %s
                            WHERE subject = %s AND session_hash <> %s
                              AND revoked_at IS NULL
                            """,
                            (
                                self._clock(),
                                context.subject,
                                _hash_token(session_token),
                            ),
                        )
                    conn.commit()
            except (psycopg.Error, IdentityProviderError) as exc:
                raise AccountError(
                    "Password changed, but other sessions could not be revoked."
                ) from exc
            return GenericMessageResponse(
                message="Password updated and other sessions revoked."
            )
        return GenericMessageResponse(message="Password updated.")

    def attempt_email_change(self) -> None:
        raise UnsupportedOperationError("Email changes are not supported.")

    # -- permanent account deletion --
    def delete_account(self, session_token: str, *, confirm: bool) -> DeletionResult:
        if confirm is not True:
            raise AccountValidationError(
                "Explicit confirmation is required to delete the account."
            )
        context = self.authenticate(session_token)
        now = self._clock()
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor(row_factory=dict_row) as cursor:
                    cursor.execute(
                        """
                        UPDATE app_account
                        SET status = 'deletion_pending', updated_at = %s
                        WHERE account_id = %s
                        """,
                        (now, context.account_id),
                    )
                    cursor.execute(
                        """
                        UPDATE app_session SET revoked_at = %s
                        WHERE account_id = %s AND revoked_at IS NULL
                        """,
                        (now, context.account_id),
                    )
                    cursor.execute(
                        "DELETE FROM app_conversation WHERE account_id = %s",
                        (context.account_id,),
                    )
                    cursor.execute(
                        "DELETE FROM app_identity_mapping WHERE account_id = %s",
                        (context.account_id,),
                    )
                    cursor.execute(
                        "DELETE FROM app_idempotency WHERE account_id = %s",
                        (context.account_id,),
                    )
                    cursor.execute(
                        """
                        INSERT INTO app_account_deletion (
                            account_id, subject, status, local_cleanup_done,
                            provider_deleted, attempts, created_at, updated_at
                        ) VALUES (%s, %s, 'pending', TRUE, FALSE, 0, %s, %s)
                        ON CONFLICT (account_id) DO UPDATE SET
                            local_cleanup_done = TRUE,
                            updated_at = EXCLUDED.updated_at
                        """,
                        (context.account_id, context.subject, now, now),
                    )
                conn.commit()
        except psycopg.Error as exc:
            raise AccountStorageError(
                "Unable to begin account deletion; account remains unchanged."
            ) from exc
        try:
            self._identity.revoke_session(session_token)
        except IdentityProviderError:
            pass
        return self._finish_provider_deletion(
            account_id=context.account_id,
            subject=context.subject,
            local_data_removed=True,
        )

    def retry_deletion(self, account_id: str) -> DeletionResult:
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor(row_factory=dict_row) as cursor:
                    cursor.execute(
                        """
                        SELECT account_id, subject, status, local_cleanup_done,
                               provider_deleted
                        FROM app_account_deletion
                        WHERE account_id = %s
                        """,
                        (account_id,),
                    )
                    row = cursor.fetchone()
        except psycopg.Error as exc:
            raise AccountStorageError("Unable to read deletion status.") from exc
        if row is None:
            raise AccountValidationError("Deletion record not found.")
        if row["provider_deleted"]:
            return DeletionResult(
                account_id=account_id,
                completed=True,
                local_data_removed=bool(row["local_cleanup_done"]),
                provider_cleanup_pending=False,
                message="Account deletion completed.",
            )
        return self._finish_provider_deletion(
            account_id=account_id,
            subject=str(row["subject"]),
            local_data_removed=bool(row["local_cleanup_done"]),
        )

    def _finish_provider_deletion(
        self, *, account_id: str, subject: str, local_data_removed: bool
    ) -> DeletionResult:
        now = self._clock()
        try:
            self._identity.delete_identity(subject)
            provider_ok = True
            error_text: str | None = None
        except IdentityProviderError:
            provider_ok = False
            error_text = "identity provider cleanup failed"
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor() as cursor:
                    cursor.execute(
                        """
                        UPDATE app_account_deletion
                        SET provider_deleted = %s,
                            status = %s,
                            attempts = attempts + 1,
                            last_error = %s,
                            updated_at = %s
                        WHERE account_id = %s
                        """,
                        (
                            provider_ok,
                            "completed" if provider_ok else "pending",
                            error_text,
                            now,
                            account_id,
                        ),
                    )
                    if provider_ok:
                        cursor.execute(
                            """
                            UPDATE app_account
                            SET status = 'deleted', updated_at = %s
                            WHERE account_id = %s
                            """,
                            (now, account_id),
                        )
                conn.commit()
        except psycopg.Error as exc:
            raise AccountStorageError(
                "Unable to record deletion status; retry is safe."
            ) from exc
        if provider_ok:
            return DeletionResult(
                account_id=account_id,
                completed=True,
                local_data_removed=local_data_removed,
                provider_cleanup_pending=False,
                message=(
                    "Account permanently deleted. Active application data and "
                    "the local identity mapping were removed. Files already "
                    "downloaded to your device cannot be retracted."
                ),
            )
        return DeletionResult(
            account_id=account_id,
            completed=False,
            local_data_removed=local_data_removed,
            provider_cleanup_pending=True,
            message=(
                "Access is revoked and active application data was removed. "
                "Provider-side cleanup is still pending and will be retried; "
                "the account cannot be restored."
            ),
        )

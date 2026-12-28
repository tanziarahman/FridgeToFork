"""Feature 1 Slice 4-6 — account-owned private conversations and history."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Mapping

import psycopg
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict

from ..app_schema import ensure_app_schema


class ConversationError(RuntimeError):
    """Base error for conversation operations."""


class ConversationNotFoundError(ConversationError):
    """Unknown, foreign, or deleted conversation without data exposure."""


class ConversationValidationError(ConversationError):
    """Invalid message or conversation input."""


class ConversationStorageError(ConversationError):
    """Persistence failure; caller must not assume a write succeeded."""


class MessageRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class ConversationView(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    conversation_id: str
    account_id: str
    title: str
    preference_revision: int
    active_generation: int
    created_at: datetime
    updated_at: datetime


class MessageView(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    message_id: str
    conversation_id: str
    account_id: str
    role: MessageRole
    content: str
    metadata: dict[str, Any] = {}
    created_at: datetime


class DeleteConversationResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    conversation_id: str
    deleted: bool
    message: str


MAX_TITLE_LENGTH = 120
MAX_MESSAGE_LENGTH = 8000
DEFAULT_CONTEXT_MAX_MESSAGES = 8
DEFAULT_CONTEXT_MAX_CHARS = 4000


class ConversationService:
    def __init__(self, database_url: str, *, clock=None) -> None:
        self._database_url = database_url
        self._clock = clock or (lambda: datetime.now(UTC))

    def create(self, account_id: str, title: str = "New conversation") -> ConversationView:
        clean_title = " ".join(title.strip().split())
        if not clean_title or len(clean_title) > MAX_TITLE_LENGTH:
            raise ConversationValidationError("Conversation title is invalid.")
        now = self._clock()
        conversation_id = f"conv-{uuid.uuid4().hex[:20]}"
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor(row_factory=dict_row) as cursor:
                    cursor.execute(
                        "SELECT status FROM app_account WHERE account_id = %s",
                        (account_id,),
                    )
                    account = cursor.fetchone()
                    if account is None or account["status"] != "active":
                        raise ConversationNotFoundError("Account is unavailable.")
                    cursor.execute(
                        """
                        INSERT INTO app_conversation (
                            conversation_id, account_id, title, created_at,
                            updated_at, preference_revision, active_generation
                        ) VALUES (%s, %s, %s, %s, %s, 0, 0)
                        """,
                        (conversation_id, account_id, clean_title, now, now),
                    )
                conn.commit()
        except psycopg.Error as exc:
            raise ConversationStorageError("Unable to create conversation.") from exc
        return ConversationView(
            conversation_id=conversation_id,
            account_id=account_id,
            title=clean_title,
            preference_revision=0,
            active_generation=0,
            created_at=now,
            updated_at=now,
        )

    def _load_owned(
        self, cursor, account_id: str, conversation_id: str
    ) -> dict[str, Any]:
        cursor.execute(
            """
            SELECT conversation_id, account_id, title, created_at, updated_at,
                   preference_revision, active_generation, active_search
            FROM app_conversation
            WHERE conversation_id = %s AND account_id = %s
              AND deleted_at IS NULL
            """,
            (conversation_id, account_id),
        )
        row = cursor.fetchone()
        if row is None:
            raise ConversationNotFoundError("Conversation not found.")
        return row

    def get(self, account_id: str, conversation_id: str) -> ConversationView:
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor(row_factory=dict_row) as cursor:
                    row = self._load_owned(cursor, account_id, conversation_id)
        except psycopg.Error as exc:
            raise ConversationStorageError("Unable to load conversation.") from exc
        return ConversationView(
            conversation_id=str(row["conversation_id"]),
            account_id=str(row["account_id"]),
            title=str(row["title"]),
            preference_revision=int(row["preference_revision"]),
            active_generation=int(row["active_generation"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def list_for_account(self, account_id: str) -> tuple[ConversationView, ...]:
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor(row_factory=dict_row) as cursor:
                    cursor.execute(
                        """
                        SELECT conversation_id, account_id, title, created_at,
                               updated_at, preference_revision, active_generation
                        FROM app_conversation
                        WHERE account_id = %s AND deleted_at IS NULL
                        ORDER BY updated_at DESC, conversation_id
                        """,
                        (account_id,),
                    )
                    rows = cursor.fetchall()
        except psycopg.Error as exc:
            raise ConversationStorageError("Unable to list conversations.") from exc
        return tuple(
            ConversationView(
                conversation_id=str(row["conversation_id"]),
                account_id=str(row["account_id"]),
                title=str(row["title"]),
                preference_revision=int(row["preference_revision"]),
                active_generation=int(row["active_generation"]),
                created_at=row["created_at"],
                updated_at=row["updated_at"],
            )
            for row in rows
        )

    def append_message(
        self,
        account_id: str,
        conversation_id: str,
        role: MessageRole | str,
        content: str,
        metadata: Mapping[str, Any] | None = None,
    ) -> MessageView:
        try:
            parsed_role = MessageRole(role)
        except ValueError as exc:
            raise ConversationValidationError("Invalid message role.") from exc
        if parsed_role is MessageRole.SYSTEM:
            raise ConversationValidationError(
                "System messages cannot be appended to a conversation."
            )
        if not isinstance(content, str):
            raise ConversationValidationError("Message content must be text.")
        if len(content) > MAX_MESSAGE_LENGTH:
            raise ConversationValidationError("Message is too long.")
        if not content.strip():
            raise ConversationValidationError("Message must not be blank.")
        if metadata is not None and not isinstance(metadata, Mapping):
            raise ConversationValidationError("Message metadata must be an object.")
        safe_metadata = dict(metadata or {})
        try:
            json.dumps(safe_metadata)
        except (TypeError, ValueError) as exc:
            raise ConversationValidationError(
                "Message metadata must be JSON serializable."
            ) from exc
        now = self._clock()
        message_id = f"msg-{uuid.uuid4().hex[:20]}"
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor(row_factory=dict_row) as cursor:
                    self._load_owned(cursor, account_id, conversation_id)
                    cursor.execute(
                        """
                        INSERT INTO app_message (
                            message_id, conversation_id, account_id, role,
                            content, metadata, created_at
                        ) VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s)
                        """,
                        (
                            message_id,
                            conversation_id,
                            account_id,
                            parsed_role.value,
                            content,
                            json.dumps(safe_metadata),
                            now,
                        ),
                    )
                    cursor.execute(
                        """
                        UPDATE app_conversation
                        SET updated_at = %s
                        WHERE conversation_id = %s AND account_id = %s
                        """,
                        (now, conversation_id, account_id),
                    )
                conn.commit()
        except ConversationError:
            raise
        except psycopg.Error as exc:
            raise ConversationStorageError("Unable to save message.") from exc
        return MessageView(
            message_id=message_id,
            conversation_id=conversation_id,
            account_id=account_id,
            role=parsed_role,
            content=content,
            metadata=safe_metadata,
            created_at=now,
        )

    def history(self, account_id: str, conversation_id: str) -> tuple[MessageView, ...]:
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor(row_factory=dict_row) as cursor:
                    self._load_owned(cursor, account_id, conversation_id)
                    cursor.execute(
                        """
                        SELECT message_id, conversation_id, account_id, role,
                               content, metadata, created_at
                        FROM app_message
                        WHERE conversation_id = %s AND account_id = %s
                        ORDER BY created_at, message_id
                        """,
                        (conversation_id, account_id),
                    )
                    rows = cursor.fetchall()
        except ConversationError:
            raise
        except psycopg.Error as exc:
            raise ConversationStorageError("Unable to load history.") from exc
        return tuple(self._message_from_row(row) for row in rows)

    @staticmethod
    def _message_from_row(row: Mapping[str, Any]) -> MessageView:
        return MessageView(
            message_id=str(row["message_id"]),
            conversation_id=str(row["conversation_id"]),
            account_id=str(row["account_id"]),
            role=MessageRole(row["role"]),
            content=str(row["content"]),
            metadata=dict(row["metadata"] or {}),
            created_at=row["created_at"],
        )

    def build_context(
        self,
        account_id: str,
        conversation_id: str,
        *,
        max_messages: int = DEFAULT_CONTEXT_MAX_MESSAGES,
        max_chars: int = DEFAULT_CONTEXT_MAX_CHARS,
    ) -> tuple[MessageView, ...]:
        """Select only this conversation's newest messages within a finite budget."""
        if max_messages < 1 or max_chars < 1:
            raise ConversationValidationError("Context budget must be positive.")
        messages = self.history(account_id, conversation_id)
        selected: list[MessageView] = []
        used = 0
        for message in reversed(messages):
            if len(selected) >= max_messages:
                break
            cost = len(message.content)
            if used + cost > max_chars and selected:
                break
            selected.append(message)
            used += cost
        selected.reverse()
        return tuple(selected)

    def delete_conversation(
        self, account_id: str, conversation_id: str, *, confirm: bool
    ) -> DeleteConversationResult:
        if confirm is not True:
            raise ConversationValidationError(
                "Explicit confirmation is required to delete a conversation."
            )
        now = self._clock()
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor(row_factory=dict_row) as cursor:
                    cursor.execute(
                        """
                        SELECT conversation_id
                        FROM app_conversation
                        WHERE conversation_id = %s AND account_id = %s
                          AND deleted_at IS NULL
                        """,
                        (conversation_id, account_id),
                    )
                    row = cursor.fetchone()
                    if row is None:
                        conn.rollback()
                        return DeleteConversationResult(
                            conversation_id=conversation_id,
                            deleted=False,
                            message="Conversation already absent.",
                        )
                    cursor.execute(
                        "DELETE FROM app_message WHERE conversation_id = %s AND account_id = %s",
                        (conversation_id, account_id),
                    )
                    cursor.execute(
                        "DELETE FROM app_conversation_preference WHERE conversation_id = %s AND account_id = %s",
                        (conversation_id, account_id),
                    )
                    cursor.execute(
                        "DELETE FROM app_selection_handle WHERE conversation_id = %s AND account_id = %s",
                        (conversation_id, account_id),
                    )
                    cursor.execute(
                        """
                        UPDATE app_conversation
                        SET deleted_at = %s, active_search = NULL, updated_at = %s
                        WHERE conversation_id = %s AND account_id = %s
                        """,
                        (now, now, conversation_id, account_id),
                    )
                conn.commit()
        except psycopg.Error as exc:
            raise ConversationStorageError(
                "Unable to delete conversation; nothing was confirmed."
            ) from exc
        return DeleteConversationResult(
            conversation_id=conversation_id,
            deleted=True,
            message="Conversation deleted.",
        )

    def export_history(
        self,
        account_id: str,
        *,
        conversation_id: str | None = None,
    ) -> dict[str, Any]:
        """On-demand export of only the signed-in account's conversation data."""
        if conversation_id is not None:
            conversations = (self.get(account_id, conversation_id),)
        else:
            conversations = self.list_for_account(account_id)
        exported_conversations: list[dict[str, Any]] = []
        total_messages = 0
        for conversation in conversations:
            messages = self.history(account_id, conversation.conversation_id)
            total_messages += len(messages)
            if total_messages > 5000:
                raise ConversationValidationError(
                    "Export exceeds the supported history size."
                )
            exported_conversations.append(
                {
                    "conversation_id": conversation.conversation_id,
                    "title": conversation.title,
                    "created_at": conversation.created_at.isoformat(),
                    "updated_at": conversation.updated_at.isoformat(),
                    "messages": [
                        {
                            "message_id": message.message_id,
                            "role": message.role.value,
                            "content": message.content,
                            "created_at": message.created_at.isoformat(),
                            "metadata": message.metadata,
                        }
                        for message in messages
                    ],
                }
            )
        return {
            "export_version": "conversation-export-v1",
            "account_id": account_id,
            "scope": "selected_conversation"
            if conversation_id is not None
            else "all_conversations",
            "conversations": exported_conversations,
        }

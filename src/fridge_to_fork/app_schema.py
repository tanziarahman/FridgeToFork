"""PostgreSQL schema bootstrap for account, conversation, and orchestration state."""

from __future__ import annotations

import psycopg

APP_SCHEMA_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS app_account (
        account_id TEXT PRIMARY KEY,
        subject TEXT NOT NULL UNIQUE,
        username TEXT NOT NULL,
        verified BOOLEAN NOT NULL DEFAULT FALSE,
        status TEXT NOT NULL DEFAULT 'active',
        created_at TIMESTAMPTZ NOT NULL,
        updated_at TIMESTAMPTZ NOT NULL
    )
    """,
    """
    DO $$
    BEGIN
        IF EXISTS (
            SELECT 1
            FROM information_schema.columns
            WHERE table_schema = current_schema()
              AND table_name = 'app_account'
              AND column_name = 'verified_email'
        ) THEN
            ALTER TABLE app_account RENAME COLUMN verified_email TO username;
        END IF;
    END;
    $$
    """,
    "DROP INDEX IF EXISTS idx_app_account_email_active",
    """
    CREATE INDEX IF NOT EXISTS idx_app_account_username_active
        ON app_account (lower(username))
        WHERE status <> 'deleted'
    """,
    """
    CREATE TABLE IF NOT EXISTS app_identity_mapping (
        subject TEXT PRIMARY KEY,
        account_id TEXT NOT NULL REFERENCES app_account(account_id)
            ON DELETE CASCADE,
        username TEXT NOT NULL,
        verified BOOLEAN NOT NULL,
        status TEXT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL,
        updated_at TIMESTAMPTZ NOT NULL
    )
    """,
    """
    DO $$
    BEGIN
        IF EXISTS (
            SELECT 1
            FROM information_schema.columns
            WHERE table_schema = current_schema()
              AND table_name = 'app_identity_mapping'
              AND column_name = 'email'
        ) THEN
            ALTER TABLE app_identity_mapping RENAME COLUMN email TO username;
        END IF;
    END;
    $$
    """,
    """
    CREATE TABLE IF NOT EXISTS app_session (
        session_hash TEXT PRIMARY KEY,
        account_id TEXT NOT NULL REFERENCES app_account(account_id)
            ON DELETE CASCADE,
        subject TEXT NOT NULL,
        device_label TEXT NOT NULL DEFAULT '',
        created_at TIMESTAMPTZ NOT NULL,
        expires_at TIMESTAMPTZ NOT NULL,
        revoked_at TIMESTAMPTZ
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_app_session_account
        ON app_session (account_id)
    """,
    """
    CREATE TABLE IF NOT EXISTS app_account_deletion (
        account_id TEXT PRIMARY KEY,
        subject TEXT NOT NULL,
        status TEXT NOT NULL,
        local_cleanup_done BOOLEAN NOT NULL DEFAULT FALSE,
        provider_deleted BOOLEAN NOT NULL DEFAULT FALSE,
        attempts INTEGER NOT NULL DEFAULT 0,
        last_error TEXT,
        created_at TIMESTAMPTZ NOT NULL,
        updated_at TIMESTAMPTZ NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS app_conversation (
        conversation_id TEXT PRIMARY KEY,
        account_id TEXT NOT NULL REFERENCES app_account(account_id)
            ON DELETE CASCADE,
        title TEXT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL,
        updated_at TIMESTAMPTZ NOT NULL,
        deleted_at TIMESTAMPTZ,
        preference_revision INTEGER NOT NULL DEFAULT 0,
        active_generation BIGINT NOT NULL DEFAULT 0,
        active_search JSONB
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_app_conversation_owner
        ON app_conversation (account_id, updated_at DESC)
    """,
    """
    CREATE TABLE IF NOT EXISTS app_message (
        message_id TEXT PRIMARY KEY,
        conversation_id TEXT NOT NULL REFERENCES app_conversation(conversation_id)
            ON DELETE CASCADE,
        account_id TEXT NOT NULL REFERENCES app_account(account_id)
            ON DELETE CASCADE,
        role TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
        content TEXT NOT NULL,
        metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
        created_at TIMESTAMPTZ NOT NULL
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_app_message_conversation
        ON app_message (conversation_id, created_at)
    """,
    """
    CREATE TABLE IF NOT EXISTS app_conversation_preference (
        conversation_id TEXT PRIMARY KEY REFERENCES app_conversation(conversation_id)
            ON DELETE CASCADE,
        account_id TEXT NOT NULL REFERENCES app_account(account_id)
            ON DELETE CASCADE,
        diet TEXT NOT NULL DEFAULT 'any',
        max_calories_per_serving INTEGER,
        nutrition_goal TEXT,
        revision INTEGER NOT NULL DEFAULT 0,
        updated_at TIMESTAMPTZ NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS app_idempotency (
        account_id TEXT NOT NULL REFERENCES app_account(account_id)
            ON DELETE CASCADE,
        scope TEXT NOT NULL,
        idempotency_key TEXT NOT NULL,
        operation TEXT NOT NULL,
        status TEXT NOT NULL,
        request JSONB NOT NULL DEFAULT '{}'::jsonb,
        response JSONB,
        created_at TIMESTAMPTZ NOT NULL,
        updated_at TIMESTAMPTZ NOT NULL,
        PRIMARY KEY (account_id, scope, idempotency_key)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS app_selection_handle (
        handle_id TEXT PRIMARY KEY,
        account_id TEXT NOT NULL REFERENCES app_account(account_id)
            ON DELETE CASCADE,
        conversation_id TEXT NOT NULL REFERENCES app_conversation(conversation_id)
            ON DELETE CASCADE,
        source TEXT NOT NULL,
        recipe_ref JSONB NOT NULL,
        generation BIGINT NOT NULL DEFAULT 0,
        created_at TIMESTAMPTZ NOT NULL,
        expires_at TIMESTAMPTZ NOT NULL
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_app_selection_handle_owner
        ON app_selection_handle (account_id, conversation_id)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_app_selection_handle_expiry
        ON app_selection_handle (expires_at)
    """,
    """
    CREATE TABLE IF NOT EXISTS app_search_result_state (
        query_id TEXT PRIMARY KEY,
        account_id TEXT NOT NULL REFERENCES app_account(account_id)
            ON DELETE CASCADE,
        conversation_id TEXT NOT NULL REFERENCES app_conversation(conversation_id)
            ON DELETE CASCADE,
        generation BIGINT NOT NULL,
        payload JSONB NOT NULL,
        created_at TIMESTAMPTZ NOT NULL,
        updated_at TIMESTAMPTZ NOT NULL
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_app_search_result_owner
        ON app_search_result_state (account_id, conversation_id, generation)
    """,
    """
    CREATE TABLE IF NOT EXISTS app_result_session (
        query_id TEXT PRIMARY KEY REFERENCES app_search_result_state(query_id)
            ON DELETE CASCADE,
        account_id TEXT NOT NULL,
        conversation_id TEXT NOT NULL,
        generation BIGINT NOT NULL,
        visible_reliable INTEGER NOT NULL DEFAULT 0,
        visible_other INTEGER NOT NULL DEFAULT 0,
        consumed_cursors JSONB NOT NULL DEFAULT '[]'::jsonb,
        updated_at TIMESTAMPTZ NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS app_relaxation_proposal (
        proposal_id TEXT PRIMARY KEY,
        account_id TEXT NOT NULL REFERENCES app_account(account_id)
            ON DELETE CASCADE,
        conversation_id TEXT NOT NULL REFERENCES app_conversation(conversation_id)
            ON DELETE CASCADE,
        preference_revision INTEGER NOT NULL,
        search_generation BIGINT NOT NULL,
        snapshot_version TEXT NOT NULL,
        path TEXT NOT NULL,
        options JSONB NOT NULL DEFAULT '[]'::jsonb,
        status TEXT NOT NULL DEFAULT 'open',
        created_at TIMESTAMPTZ NOT NULL,
        updated_at TIMESTAMPTZ NOT NULL
    )
    """,
)


def ensure_app_schema(connection: psycopg.Connection) -> None:
    with connection.cursor() as cursor:
        for statement in APP_SCHEMA_STATEMENTS:
            cursor.execute(statement)

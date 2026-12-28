"""Feature 3 preference validation, atomic revision updates, and clear policy."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

import psycopg
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..app_schema import ensure_app_schema
from ..conversations.service import ConversationNotFoundError
from ..ingredient_search.contracts import (
    DietPreference,
    NutritionGoal,
    PreferenceCriteria,
)


class PreferenceError(RuntimeError):
    """Base feature 3 error."""


class PreferenceValidationError(PreferenceError):
    """Unsupported preference value or malformed update."""


class PreferenceRevisionConflict(PreferenceError):
    """Expected revision or generation does not match current state."""


class PreferenceStorageError(PreferenceError):
    """Atomic preference persistence failed."""


class PreferenceField(StrEnum):
    DIET = "diet"
    MAX_CALORIES_PER_SERVING = "max_calories_per_serving"
    NUTRITION_GOAL = "nutrition_goal"


class PreferenceUpdate(BaseModel):
    """Partial update: omitted fields are preserved; clear_fields reset to default."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    diet: DietPreference | None = None
    max_calories_per_serving: int | None = None
    nutrition_goal: NutritionGoal | None = None
    clear_fields: tuple[PreferenceField, ...] = ()

    @field_validator("max_calories_per_serving", mode="before")
    @classmethod
    def validate_calories_strict_integer(cls, value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("max_calories_per_serving must be a whole number")
        if value < 1 or value > 5000:
            raise ValueError("max_calories_per_serving must be between 1 and 5000")
        return value

    @field_validator("clear_fields")
    @classmethod
    def dedupe_clear_fields(
        cls, value: tuple[PreferenceField, ...]
    ) -> tuple[PreferenceField, ...]:
        if len(set(value)) != len(value):
            raise ValueError("duplicate clear_fields entries")
        return value

    @model_validator(mode="after")
    def reject_conflicting_set_and_clear(self) -> "PreferenceUpdate":
        provided = set()
        if "diet" in self.model_fields_set:
            provided.add(PreferenceField.DIET)
        if "max_calories_per_serving" in self.model_fields_set:
            provided.add(PreferenceField.MAX_CALORIES_PER_SERVING)
        if "nutrition_goal" in self.model_fields_set:
            provided.add(PreferenceField.NUTRITION_GOAL)
        conflict = provided & set(self.clear_fields)
        if conflict:
            raise ValueError(
                "a field cannot be both set and cleared in one update"
            )
        return self


class PreferenceState(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    conversation_id: str
    diet: DietPreference = DietPreference.ANY
    max_calories_per_serving: int | None = None
    nutrition_goal: NutritionGoal | None = None
    revision: int = 0
    updated_at: datetime | None = None

    def criteria(self) -> PreferenceCriteria:
        return PreferenceCriteria(
            diet=self.diet,
            max_calories_per_serving=self.max_calories_per_serving,
            nutrition_goal=self.nutrition_goal,
        )


def validate_preference_update(update: PreferenceUpdate) -> PreferenceUpdate:
    return update


def merge_preferences(
    current: PreferenceState, update: PreferenceUpdate
) -> PreferenceState:
    """Feature 3 pure merge: only supplied or explicitly cleared fields change."""
    diet = current.diet
    calories = current.max_calories_per_serving
    goal = current.nutrition_goal
    if "diet" in update.model_fields_set:
        if update.diet is None:
            raise PreferenceValidationError(
                "Diet must be any, vegetarian, or non-vegetarian; use clear_fields."
            )
        diet = update.diet
    if "max_calories_per_serving" in update.model_fields_set:
        if update.max_calories_per_serving is None:
            raise PreferenceValidationError(
                "Calorie limit requires an integer 1-5000; use clear_fields to clear."
            )
        calories = update.max_calories_per_serving
    if "nutrition_goal" in update.model_fields_set:
        if update.nutrition_goal is None:
            raise PreferenceValidationError(
                "Use clear_fields to clear a nutrition goal."
            )
        goal = update.nutrition_goal
    for field in update.clear_fields:
        if field is PreferenceField.DIET:
            diet = DietPreference.ANY
        elif field is PreferenceField.MAX_CALORIES_PER_SERVING:
            calories = None
        elif field is PreferenceField.NUTRITION_GOAL:
            goal = None
    return PreferenceState(
        conversation_id=current.conversation_id,
        diet=diet,
        max_calories_per_serving=calories,
        nutrition_goal=goal,
        revision=current.revision,
        updated_at=current.updated_at,
    )


class PreferenceService:
    def __init__(self, database_url: str, *, clock=None) -> None:
        self._database_url = database_url
        self._clock = clock or (lambda: datetime.now(UTC))

    def _load_owned(
        self,
        cursor,
        account_id: str,
        conversation_id: str,
        *,
        lock: bool = False,
    ) -> dict[str, Any]:
        query = """
            SELECT conversation_id
            FROM app_conversation
            WHERE conversation_id = %s AND account_id = %s
              AND deleted_at IS NULL
            """
        if lock:
            query += " FOR UPDATE"
        cursor.execute(query, (conversation_id, account_id))
        row = cursor.fetchone()
        if row is None:
            raise ConversationNotFoundError("Conversation not found.")
        return row

    def get(self, account_id: str, conversation_id: str) -> PreferenceState:
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor(row_factory=dict_row) as cursor:
                    self._load_owned(cursor, account_id, conversation_id)
                    cursor.execute(
                        """
                        SELECT diet, max_calories_per_serving, nutrition_goal,
                               revision, updated_at
                        FROM app_conversation_preference
                        WHERE conversation_id = %s AND account_id = %s
                        """,
                        (conversation_id, account_id),
                    )
                    row = cursor.fetchone()
        except ConversationNotFoundError:
            raise
        except psycopg.Error as exc:
            raise PreferenceStorageError("Unable to load preferences.") from exc
        if row is None:
            return PreferenceState(conversation_id=conversation_id)
        return PreferenceState(
            conversation_id=conversation_id,
            diet=DietPreference(row["diet"]),
            max_calories_per_serving=row["max_calories_per_serving"],
            nutrition_goal=(
                NutritionGoal(row["nutrition_goal"])
                if row["nutrition_goal"] is not None
                else None
            ),
            revision=int(row["revision"]),
            updated_at=row["updated_at"],
        )

    def update(
        self,
        account_id: str,
        conversation_id: str,
        expected_revision: int,
        update: PreferenceUpdate,
    ) -> PreferenceState:
        validate_preference_update(update)
        now = self._clock()
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor(row_factory=dict_row) as cursor:
                    self._load_owned(
                        cursor, account_id, conversation_id, lock=True
                    )
                    cursor.execute(
                        """
                        SELECT diet, max_calories_per_serving, nutrition_goal,
                               revision, updated_at
                        FROM app_conversation_preference
                        WHERE conversation_id = %s AND account_id = %s
                        FOR UPDATE
                        """,
                        (conversation_id, account_id),
                    )
                    row = cursor.fetchone()
                    current = (
                        PreferenceState(conversation_id=conversation_id)
                        if row is None
                        else PreferenceState(
                            conversation_id=conversation_id,
                            diet=DietPreference(row["diet"]),
                            max_calories_per_serving=row["max_calories_per_serving"],
                            nutrition_goal=(
                                NutritionGoal(row["nutrition_goal"])
                                if row["nutrition_goal"] is not None
                                else None
                            ),
                            revision=int(row["revision"]),
                            updated_at=row["updated_at"],
                        )
                    )
                    if current.revision != expected_revision:
                        conn.rollback()
                        raise PreferenceRevisionConflict(
                            "Preferences changed; reload before updating."
                        )
                    merged = merge_preferences(current, update)
                    new_revision = current.revision + 1
                    cursor.execute(
                        """
                        INSERT INTO app_conversation_preference (
                            conversation_id, account_id, diet,
                            max_calories_per_serving, nutrition_goal, revision,
                            updated_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (conversation_id) DO UPDATE SET
                            diet = EXCLUDED.diet,
                            max_calories_per_serving = EXCLUDED.max_calories_per_serving,
                            nutrition_goal = EXCLUDED.nutrition_goal,
                            revision = EXCLUDED.revision,
                            updated_at = EXCLUDED.updated_at
                        WHERE app_conversation_preference.account_id = EXCLUDED.account_id
                          AND app_conversation_preference.revision = %s
                        RETURNING revision
                        """,
                        (
                            conversation_id,
                            account_id,
                            merged.diet.value,
                            merged.max_calories_per_serving,
                            merged.nutrition_goal.value
                            if merged.nutrition_goal is not None
                            else None,
                            new_revision,
                            now,
                            current.revision,
                        ),
                    )
                    persisted = cursor.fetchone()
                    if persisted is None or int(persisted["revision"]) != new_revision:
                        conn.rollback()
                        raise PreferenceRevisionConflict(
                            "Preferences changed; reload before updating."
                        )
                    cursor.execute(
                        """
                        UPDATE app_conversation
                        SET preference_revision = %s, updated_at = %s
                        WHERE conversation_id = %s AND account_id = %s
                        """,
                        (new_revision, now, conversation_id, account_id),
                    )
                conn.commit()
        except (PreferenceError, ConversationNotFoundError):
            raise
        except psycopg.Error as exc:
            raise PreferenceStorageError(
                "Unable to save preferences; previous values are unchanged."
            ) from exc
        return PreferenceState(
            conversation_id=conversation_id,
            diet=merged.diet,
            max_calories_per_serving=merged.max_calories_per_serving,
            nutrition_goal=merged.nutrition_goal,
            revision=new_revision,
            updated_at=now,
        )

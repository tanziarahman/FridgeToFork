"""Request body models for the browser JSON API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict


class StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RegisterBody(StrictBody):
    email: str
    password: str


class EmailBody(StrictBody):
    email: str


class VerifyBody(StrictBody):
    email: str
    code: str


class SignInBody(StrictBody):
    email: str
    password: str


class ResetConfirmBody(StrictBody):
    token: str
    new_password: str


class ChangePasswordBody(StrictBody):
    current_password: str
    new_password: str
    revoke_other_sessions: bool = False


class DeleteAccountBody(StrictBody):
    confirm: bool = False


class RetryDeletionBody(StrictBody):
    account_id: str


class ConversationCreateBody(StrictBody):
    title: str = "New conversation"


class DeleteConversationBody(StrictBody):
    confirm: bool = False


class PreferenceUpdateBody(StrictBody):
    expected_revision: int
    diet: str | None = None
    max_calories_per_serving: int | None = None
    nutrition_goal: str | None = None
    clear_fields: list[str] = []


class SendMessageBody(StrictBody):
    mode: Literal["free", "ingredients", "dish"] = "free"
    text: str | None = None
    ingredients_text: str | None = None
    cuisine_id: str | None = None
    cuisine_snapshot_version: str | None = None
    recipe_name: str | None = None
    expected_preference_revision: int | None = None
    idempotency_key: str | None = None


class NextPageBody(StrictBody):
    cursor: str


class OpenRecipeBody(StrictBody):
    query_id: str
    candidate_id: str
    substitute_ingredient: str | None = None
    idempotency_key: str | None = None


class SubstituteBody(StrictBody):
    ingredient: str
    idempotency_key: str | None = None


class ConfirmRelaxationBody(StrictBody):
    option_kind: str

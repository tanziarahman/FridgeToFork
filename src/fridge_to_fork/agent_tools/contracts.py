"""Feature 10 shared tool contracts: registry names, call/result taxonomy, envelopes, replies."""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..ingredient_search.contracts import PreferenceCriteria
from ..recipe_data.detail_read import LocalRecipeDetailRecord
from ..recipes.service import RecipeDetailView
from ..search_results.contracts import ResultCard
from ..search_start.contracts import SearchPath, parse_ingredient_text

MAX_TOOL_ARG_INGREDIENT_TEXT = 1000
MAX_TOOL_ARG_RECIPE_NAME = 160
MAX_TOOL_ARG_HANDLE = 80
MAX_TOOL_REASON = 160
MAX_EXPLANATION_LENGTH = 1200
MAX_TOOL_RESULT_BYTES = 65536

_HANDLE_RE = re.compile(r"^[A-Za-z0-9_-]{3,80}$")


class ToolName(StrEnum):
    FIND_BY_INGREDIENTS = "find_by_ingredients"
    FIND_BY_DISH = "find_by_dish"
    COMPARE_INGREDIENTS = "compare_ingredients"
    GET_ESSENTIAL_OPTIONAL = "get_essential_optional"
    GET_RECIPE = "get_recipe"
    SUGGEST_SUBSTITUTE = "suggest_substitute"
    FIND_RECIPE_WEB = "find_recipe_web"
    FIND_ARTICLES = "find_articles"
    FIND_VIDEOS = "find_videos"


TOOL_NAMES: tuple[ToolName, ...] = tuple(ToolName)


class ToolStatus(StrEnum):
    SUCCESS = "SUCCESS"
    NO_MATCH = "NO_MATCH"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    UNAUTHORIZED = "UNAUTHORIZED"
    PROVIDER_FAILURE = "PROVIDER_FAILURE"
    UNAVAILABLE = "UNAVAILABLE"
    STALE = "STALE"


class ReplyStatus(StrEnum):
    SUCCESS = "SUCCESS"
    NO_MATCH = "NO_MATCH"
    CLARIFICATION = "CLARIFICATION"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    UNAUTHORIZED = "UNAUTHORIZED"
    PROVIDER_FAILURE = "PROVIDER_FAILURE"
    UNAVAILABLE = "UNAVAILABLE"
    STALE = "STALE"
    IN_PROGRESS = "IN_PROGRESS"


class ToolExecutionError(RuntimeError):
    """Implementation error carrying a bounded taxonomy status and reason."""

    def __init__(self, status: ToolStatus, reason: str) -> None:
        super().__init__(reason)
        self.status = status
        self.reason = reason


class RequestEnvelope(BaseModel):
    """Server-authored Feature 1 request envelope referenced by tool calls."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    account_id: str = Field(min_length=1, max_length=120)
    conversation_id: str = Field(min_length=1, max_length=120)
    idempotency_key: str = Field(min_length=1, max_length=160)
    correlation_id: str = Field(min_length=1, max_length=120)
    generation: int = Field(default=0, ge=0)
    preference_revision: int = Field(default=0, ge=0)
    query_id: str | None = Field(default=None, max_length=100)

    @property
    def envelope_ref(self) -> str:
        return f"{self.correlation_id}:{self.generation}"


class RevisionRef(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    preference_revision: int = Field(default=0, ge=0)
    generation: int = Field(default=0, ge=0)
    snapshot_version: str | None = None
    query_id: str | None = None
    source_revision: str | None = None


class ToolCall(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    tool: ToolName
    arguments: dict[str, Any] = Field(default_factory=dict)
    envelope_ref: str = ""


class ToolResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    tool: ToolName | None = None
    status: ToolStatus
    data: dict[str, Any] | None = None
    reason: str | None = Field(default=None, max_length=MAX_TOOL_REASON)
    revision_ref: RevisionRef = Field(default_factory=RevisionRef)

    @model_validator(mode="after")
    def enforce_data_taxonomy(self) -> "ToolResult":
        if self.status is ToolStatus.SUCCESS:
            if self.data is None:
                raise ValueError("SUCCESS tool results require a data object")
        elif self.data is not None:
            raise ValueError("Only SUCCESS tool results may carry data")
        return self


# Per-tool allow-listed argument contracts (extra fields forbidden).

def _validate_ingredients_text(value: str) -> str:
    names = parse_ingredient_text(value)
    if not names:
        raise ValueError("Enter at least one ingredient.")
    if len(names) > 20:
        raise ValueError("Enter at most 20 ingredients.")
    if any(len(name) > 80 for name in names):
        raise ValueError("An ingredient name is too long.")
    return value


class FindByIngredientsArgs(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    ingredients_text: str = Field(max_length=MAX_TOOL_ARG_INGREDIENT_TEXT)
    cuisine_id: str | None = Field(default=None, max_length=80)
    cuisine_snapshot_version: str | None = Field(default=None, max_length=100)

    @field_validator("ingredients_text")
    @classmethod
    def validate_ingredients(cls, value: str) -> str:
        return _validate_ingredients_text(value)

    @field_validator("cuisine_id", "cuisine_snapshot_version")
    @classmethod
    def validate_cuisine_text(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("Cuisine fields must not be blank.")
        return value

    @model_validator(mode="after")
    def cuisine_version_requires_id(self) -> "FindByIngredientsArgs":
        if self.cuisine_snapshot_version is not None and self.cuisine_id is None:
            raise ValueError("Cuisine snapshot version requires a cuisine id.")
        return self


class _NamedRecipeArgs(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    recipe_name: str = Field(max_length=MAX_TOOL_ARG_RECIPE_NAME)

    @field_validator("recipe_name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if not cleaned:
            raise ValueError("Recipe name is required.")
        if len(cleaned) > MAX_TOOL_ARG_RECIPE_NAME:
            raise ValueError("Recipe name is too long.")
        return cleaned


class FindByDishArgs(_NamedRecipeArgs):
    pass


class FindRecipeWebArgs(_NamedRecipeArgs):
    pass


class FindArticlesArgs(_NamedRecipeArgs):
    pass


class FindVideosArgs(_NamedRecipeArgs):
    pass


class _HandleArgs(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    handle_id: str = Field(min_length=3, max_length=MAX_TOOL_ARG_HANDLE)

    @field_validator("handle_id")
    @classmethod
    def validate_handle(cls, value: str) -> str:
        cleaned = value.strip()
        if not _HANDLE_RE.fullmatch(cleaned):
            raise ValueError("Selection handle is invalid.")
        return cleaned


class GetRecipeArgs(_HandleArgs):
    pass


class CompareIngredientsArgs(_HandleArgs):
    pass


class GetEssentialOptionalArgs(_HandleArgs):
    pass


class SuggestSubstituteArgs(_HandleArgs):
    ingredient: str = Field(min_length=1, max_length=80)

    @field_validator("ingredient")
    @classmethod
    def validate_ingredient(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if not cleaned:
            raise ValueError("Ingredient is required.")
        return cleaned


TOOL_ARGUMENT_MODELS: dict[ToolName, type[BaseModel]] = {
    ToolName.FIND_BY_INGREDIENTS: FindByIngredientsArgs,
    ToolName.FIND_BY_DISH: FindByDishArgs,
    ToolName.COMPARE_INGREDIENTS: CompareIngredientsArgs,
    ToolName.GET_ESSENTIAL_OPTIONAL: GetEssentialOptionalArgs,
    ToolName.GET_RECIPE: GetRecipeArgs,
    ToolName.SUGGEST_SUBSTITUTE: SuggestSubstituteArgs,
    ToolName.FIND_RECIPE_WEB: FindRecipeWebArgs,
    ToolName.FIND_ARTICLES: FindArticlesArgs,
    ToolName.FIND_VIDEOS: FindVideosArgs,
}


class IntentKind(StrEnum):
    INTENT = "INTENT"
    CLARIFICATION = "CLARIFICATION"
    VALIDATION_ERROR = "VALIDATION_ERROR"


class ModelIntentDecision(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: IntentKind
    ingredients_text: str | None = None
    recipe_name: str | None = None
    cuisine_id: str | None = None
    cuisine_snapshot_version: str | None = None
    clarification_question: str | None = None
    message: str = ""


class AgentReply(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    status: ReplyStatus
    intent_source: Literal["typed", "free_form"] = "typed"
    path: SearchPath | None = None
    reason: str | None = Field(default=None, max_length=MAX_TOOL_REASON)
    query_id: str | None = None
    generation: int = Field(default=0, ge=0)
    preference_revision: int = Field(default=0, ge=0)
    tool_results: tuple[ToolResult, ...] = ()
    cards: tuple[ResultCard, ...] = ()
    detail: RecipeDetailView | None = None
    links: tuple[dict[str, str], ...] = ()
    facts: dict[str, Any] = Field(default_factory=dict)
    explanation: str = ""
    message: str = ""
    clarification_question: str | None = Field(default=None, max_length=400)
    idempotent_replay: bool = False

    @property
    def visible_text(self) -> str:
        return self.explanation or self.message


__all__ = [
    "AgentReply",
    "CompareIngredientsArgs",
    "FindArticlesArgs",
    "FindByDishArgs",
    "FindByIngredientsArgs",
    "FindRecipeWebArgs",
    "FindVideosArgs",
    "GetEssentialOptionalArgs",
    "GetRecipeArgs",
    "IntentKind",
    "MAX_EXPLANATION_LENGTH",
    "MAX_TOOL_RESULT_BYTES",
    "ModelIntentDecision",
    "ReplyStatus",
    "RequestEnvelope",
    "RevisionRef",
    "SuggestSubstituteArgs",
    "TOOL_ARGUMENT_MODELS",
    "TOOL_NAMES",
    "ToolCall",
    "ToolExecutionError",
    "ToolName",
    "ToolResult",
    "ToolStatus",
    "LocalRecipeDetailRecord",
    "PreferenceCriteria",
]

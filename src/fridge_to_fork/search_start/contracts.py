"""Feature 2/3/4/5 shared typed search request, outcome, and result-state contracts."""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..ingredient_search.contracts import (
    CatalogResponse,
    DietPreference,
    NutritionGoal,
    PreferenceCriteria,
)
from ..ingredient_search.outcomes import IngredientSearchOutcome
from ..recipe_data.dish_search import LocalDishSearchResponse
from ..recipe_data.web_recipes import ValidatedWebRecipe

MAX_RECIPE_NAME_LENGTH = 160
MAX_INGREDIENTS = 20
MAX_INGREDIENT_LENGTH = 80
MAX_INGREDIENT_TEXT_LENGTH = 1000


class SearchPath(StrEnum):
    INGREDIENTS = "ingredients"
    RECIPE_NAME = "recipe_name"


class SearchStartError(RuntimeError):
    """Base error for typed search start."""


class SearchValidationError(SearchStartError):
    """Invalid path-specific input or stale cuisine selection."""


class SearchIdempotencyConflict(SearchStartError):
    """Same idempotency key was reused with a different request payload."""


class SearchDispatchError(SearchStartError):
    """Owning search module failed; never treated as an empty result."""


def parse_ingredient_text(text: str) -> tuple[str, ...]:
    if not isinstance(text, str):
        raise SearchValidationError("Ingredients must be text.")
    raw = [piece.strip() for piece in text.split(",")]
    seen: set[str] = set()
    cleaned: list[str] = []
    for item in raw:
        if not item:
            continue
        normalized = " ".join(item.split())
        key = normalized.casefold()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(normalized)
    return tuple(cleaned)


class IngredientSearchStartRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    path: Literal["ingredients"] = "ingredients"
    ingredients_text: str = Field(max_length=MAX_INGREDIENT_TEXT_LENGTH)
    cuisine_id: str | None = None
    cuisine_snapshot_version: str | None = None

    @field_validator("ingredients_text")
    @classmethod
    def validate_ingredients_text(cls, value: str) -> str:
        names = parse_ingredient_text(value)
        if not names:
            raise ValueError("Enter at least one ingredient.")
        if len(names) > MAX_INGREDIENTS:
            raise ValueError(f"Enter at most {MAX_INGREDIENTS} ingredients.")
        if any(len(name) > MAX_INGREDIENT_LENGTH for name in names):
            raise ValueError("An ingredient name is too long.")
        return value

    @model_validator(mode="after")
    def validate_cuisine_pair(self) -> "IngredientSearchStartRequest":
        if (self.cuisine_id is None) != (self.cuisine_snapshot_version is None):
            raise ValueError(
                "Cuisine selection requires its catalogue snapshot version."
            )
        if self.cuisine_id is not None:
            if not self.cuisine_id.strip() or not self.cuisine_snapshot_version.strip():
                raise ValueError("Cuisine selection is invalid.")
        return self

    @property
    def ingredient_names(self) -> tuple[str, ...]:
        return parse_ingredient_text(self.ingredients_text)


class RecipeNameSearchStartRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    path: Literal["recipe_name"] = "recipe_name"
    recipe_name: str = Field(max_length=MAX_RECIPE_NAME_LENGTH)

    @field_validator("recipe_name")
    @classmethod
    def validate_recipe_name(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if not cleaned:
            raise ValueError("Enter a recipe name.")
        if len(cleaned) > MAX_RECIPE_NAME_LENGTH:
            raise ValueError("Recipe name is too long.")
        return cleaned


SearchStartRequest = IngredientSearchStartRequest | RecipeNameSearchStartRequest


def parse_typed_search_request(
    selected_path: str | None, fields: dict[str, Any]
) -> SearchStartRequest:
    """Enforce mutually exclusive path fields at the application boundary."""
    if selected_path not in {path.value for path in SearchPath}:
        raise SearchValidationError("Select a search path before continuing.")
    try:
        path = SearchPath(selected_path)
    except ValueError as exc:
        raise SearchValidationError("Select a valid search path.") from exc
    allowed = (
        {"ingredients_text", "cuisine_id", "cuisine_snapshot_version"}
        if path is SearchPath.INGREDIENTS
        else {"recipe_name"}
    )
    unexpected = set(fields) - allowed
    if unexpected:
        raise SearchValidationError(
            "Fields do not match the selected search path: "
            + ", ".join(sorted(unexpected))
        )
    try:
        if path is SearchPath.INGREDIENTS:
            return IngredientSearchStartRequest(**fields)
        return RecipeNameSearchStartRequest(**fields)
    except ValueError as exc:
        raise SearchValidationError(str(exc)) from exc


class SearchFormState(BaseModel):
    """Pure path selection/confirmation state for Feature 2 Slice 2."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    selected_path: SearchPath | None = None
    confirmed: bool = False
    recipe_name: str = ""
    ingredients_text: str = ""
    cuisine_id: str | None = None
    cuisine_snapshot_version: str | None = None
    validation_message: str | None = None

    def select(self, path: SearchPath | str) -> "SearchFormState":
        try:
            parsed = SearchPath(path)
        except ValueError:
            return self.model_copy(
                update={"validation_message": "Select a valid search path."}
            )
        if self.selected_path is not None and parsed is not self.selected_path:
            return self.model_copy(
                update={
                    "selected_path": parsed,
                    "confirmed": False,
                    "recipe_name": "",
                    "ingredients_text": "",
                    "cuisine_id": None,
                    "cuisine_snapshot_version": None,
                    "validation_message": None,
                }
            )
        return self.model_copy(
            update={"selected_path": parsed, "validation_message": None}
        )

    def clear_selection(self) -> "SearchFormState":
        return SearchFormState()

    def confirm(self) -> "SearchFormState":
        if self.selected_path is None:
            return self.model_copy(
                update={"validation_message": "Choose a search path first."}
            )
        return self.model_copy(
            update={"confirmed": True, "validation_message": None}
        )

    def back(self) -> "SearchFormState":
        return SearchFormState()

    def edit(self, **fields: str | None) -> "SearchFormState":
        updated = self.model_copy(update=fields)
        if updated.selected_path is SearchPath.RECIPE_NAME and (
            updated.cuisine_id or updated.cuisine_snapshot_version
        ):
            return self.model_copy(
                update={
                    "validation_message": "Cuisine is only available for ingredients."
                }
            )
        return updated

    @property
    def search_enabled(self) -> bool:
        if not self.confirmed:
            return False
        if self.selected_path is SearchPath.RECIPE_NAME:
            return bool(self.recipe_name.strip())
        if self.selected_path is SearchPath.INGREDIENTS:
            return bool(parse_ingredient_text(self.ingredients_text))
        return False

    def to_typed_request(self) -> SearchStartRequest:
        if not self.search_enabled:
            raise SearchValidationError(
                self.validation_message or "Complete the selected form first."
            )
        if self.selected_path is SearchPath.RECIPE_NAME:
            return parse_typed_search_request(
                self.selected_path, {"recipe_name": self.recipe_name}
            )
        fields: dict[str, Any] = {"ingredients_text": self.ingredients_text}
        if self.cuisine_id is not None:
            fields["cuisine_id"] = self.cuisine_id
            fields["cuisine_snapshot_version"] = self.cuisine_snapshot_version
        return parse_typed_search_request(self.selected_path.value, fields)


class CuisineValidationStatus(StrEnum):
    VALID = "VALID"
    ANY = "ANY"
    STALE = "STALE"
    INVALID = "INVALID"
    UNAVAILABLE = "UNAVAILABLE"


class CuisineSelectionResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    status: CuisineValidationStatus
    snapshot_version: str | None = None
    message: str = ""


class WebCandidateResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    recipe: ValidatedWebRecipe
    cache_key: str | None = None
    transient_ref: str | None = None
    unverified: bool = False
    preference_failure_reason: str | None = None


class SearchExecutionStatus(StrEnum):
    COMPLETED = "COMPLETED"
    IN_PROGRESS = "IN_PROGRESS"
    FAILED = "FAILED"


class TerminalSearchStatus(StrEnum):
    SUCCESS = "SUCCESS"
    NO_MATCH = "NO_MATCH"
    PREFERENCE_NO_MATCH = "PREFERENCE_NO_MATCH"
    NO_PLAUSIBLE_LOCAL_MATCH = "NO_PLAUSIBLE_LOCAL_MATCH"
    WEB_PROVIDER_FAILURE = "WEB_PROVIDER_FAILURE"
    WEB_NO_RESULTS = "WEB_NO_RESULTS"
    WEB_INVALID_EXTRACTION = "WEB_INVALID_EXTRACTION"
    WEB_FALLBACK_UNAVAILABLE = "WEB_FALLBACK_UNAVAILABLE"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    STALE = "STALE"
    UNAVAILABLE = "UNAVAILABLE"
    FAILED = "FAILED"


class SearchExecutionResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    status: SearchExecutionStatus
    terminal_status: TerminalSearchStatus | None = None
    path: SearchPath
    query_id: str | None = None
    conversation_id: str
    account_id: str
    generation: int = 0
    preference_revision: int = 0
    snapshot_version: str | None = None
    action: str | None = None
    ingredient_catalog_response: CatalogResponse | None = None
    ingredient_outcome: IngredientSearchOutcome | None = None
    dish_response: LocalDishSearchResponse | None = None
    web_candidates: tuple[WebCandidateResult, ...] = ()
    recognized_ingredient_names: tuple[str, ...] = ()
    relaxation_proposal_id: str | None = None
    error_message: str | None = None


class RelaxationOptionKind(StrEnum):
    CLEAR_DIET = "CLEAR_DIET"
    RAISE_CALORIES = "RAISE_CALORIES"


class RelaxationOption(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: RelaxationOptionKind
    current_value: str | int | None = None
    proposed_value: str | int | None = None
    label: str
    evidence_note: str = ""


class RelaxationProposal(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    proposal_id: str
    conversation_id: str
    preference_revision: int
    search_generation: int
    snapshot_version: str
    path: SearchPath
    options: tuple[RelaxationOption, ...]
    status: str = "open"


class RelaxationConfirmation(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    proposal_id: str
    option_kind: RelaxationOptionKind
    expected_preference_revision: int
    expected_generation: int
    expected_snapshot_version: str


class PreferenceView(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    diet: DietPreference = DietPreference.ANY
    max_calories_per_serving: int | None = None
    nutrition_goal: NutritionGoal | None = None
    revision: int = 0

    def criteria(self) -> PreferenceCriteria:
        return PreferenceCriteria(
            diet=self.diet,
            max_calories_per_serving=self.max_calories_per_serving,
            nutrition_goal=self.nutrition_goal,
        )

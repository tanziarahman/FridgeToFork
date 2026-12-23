"""Typed in-process boundary for ingredient search and the Feature 8 catalogue."""

from enum import StrEnum
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class DietPreference(StrEnum):
    ANY = "any"
    VEGETARIAN = "vegetarian"
    NON_VEGETARIAN = "non-vegetarian"


class NutritionGoal(StrEnum):
    HIGH_PROTEIN = "high-protein"
    LOW_CARB = "low-carb"
    LOW_FAT = "low-fat"


class IngredientRole(StrEnum):
    ESSENTIAL = "ESSENTIAL"
    OPTIONAL = "OPTIONAL"


class RoleReviewStatus(StrEnum):
    APPROVED = "approved"
    PENDING_REVIEW = "pending_review"
    REJECTED = "rejected"


class PreferenceKey(StrEnum):
    DIET = "diet"
    MAX_CALORIES_PER_SERVING = "max_calories_per_serving"
    NUTRITION_GOAL = "nutrition_goal"


class PreferenceMatch(StrEnum):
    MATCH = "MATCH"
    NO_MATCH = "NO_MATCH"
    UNKNOWN = "UNKNOWN"


class PreferenceValueStatus(StrEnum):
    KNOWN = "KNOWN"
    ESTIMATED = "ESTIMATED"
    UNAVAILABLE = "UNAVAILABLE"


class CatalogStatus(StrEnum):
    SUCCESS = "SUCCESS"
    NO_MATCH = "NO_MATCH"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    UNAUTHORIZED = "UNAUTHORIZED"
    UNAVAILABLE = "UNAVAILABLE"
    STALE = "STALE"


class CatalogReason(StrEnum):
    NO_CANDIDATES = "NO_CANDIDATES"
    CUISINE_NO_MATCH = "CUISINE_NO_MATCH"
    PREFERENCE_NO_MATCH = "PREFERENCE_NO_MATCH"
    STALE_CUISINE = "STALE_CUISINE"
    STALE_SNAPSHOT = "STALE_SNAPSHOT"
    CATALOGUE_UNAVAILABLE = "CATALOGUE_UNAVAILABLE"


class PreferenceCriteria(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    diet: DietPreference = DietPreference.ANY
    max_calories_per_serving: int | None = Field(default=None, ge=1, le=5000)
    nutrition_goal: NutritionGoal | None = None


class IngredientCatalogQuery(BaseModel):
    """Validated request sent from Feature 4 to Feature 8."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    ingredient_names: tuple[str, ...] = Field(min_length=1)
    cuisine_id: str | None = None
    cuisine_snapshot_version: str | None = None
    preferences: PreferenceCriteria = Field(default_factory=PreferenceCriteria)
    preference_revision: int = Field(ge=0)
    search_generation: str = Field(min_length=1)

    @field_validator("ingredient_names")
    @classmethod
    def require_non_blank_ingredients(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        if any(not value.strip() for value in values):
            raise ValueError("ingredient names must not be blank")
        return values

    @model_validator(mode="after")
    def validate_cuisine_snapshot(self) -> Self:
        if (self.cuisine_id is None) != (self.cuisine_snapshot_version is None):
            raise ValueError(
                "a selected cuisine and its catalogue snapshot version must be "
                "provided together"
            )
        if self.cuisine_id is not None and not self.cuisine_id.strip():
            raise ValueError("cuisine_id must not be blank")
        if (
            self.cuisine_snapshot_version is not None
            and not self.cuisine_snapshot_version.strip()
        ):
            raise ValueError("cuisine_snapshot_version must not be blank")
        return self


class IngredientResolution(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    raw_name: str
    canonical_name: str
    provenance: str


class RoleAssignment(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    canonical_ingredient: str
    role: IngredientRole | None
    review_status: RoleReviewStatus
    confidence: float | None = Field(default=None, ge=0, le=1)
    provenance: str


class PreferenceEvidence(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    preference: PreferenceKey
    match: PreferenceMatch
    value_status: PreferenceValueStatus
    provenance: str

    @model_validator(mode="after")
    def estimated_calories_are_not_a_strict_match(self) -> Self:
        if (
            self.preference is PreferenceKey.MAX_CALORIES_PER_SERVING
            and self.value_status is PreferenceValueStatus.ESTIMATED
            and self.match is PreferenceMatch.MATCH
        ):
            raise ValueError("estimated calories cannot meet a strict calorie limit")
        return self


class CatalogCandidate(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    recipe_id: str
    source_srno: str
    recipe_name: str
    snapshot_version: str
    ingredient_roles: tuple[RoleAssignment, ...]
    preference_evidence: tuple[PreferenceEvidence, ...]
    provenance: tuple[str, ...]


class CatalogResponse(BaseModel):
    """Snapshot-bound data and status returned by Feature 8."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    status: CatalogStatus
    reason: CatalogReason | None = None
    snapshot_version: str | None = None
    recognized_ingredients: tuple[IngredientResolution, ...] = ()
    unrecognized_ingredients: tuple[str, ...] = ()
    candidates: tuple[CatalogCandidate, ...] = ()

    @model_validator(mode="after")
    def validate_snapshot_consistency(self) -> Self:
        if self.status is CatalogStatus.SUCCESS and self.snapshot_version is None:
            raise ValueError("a successful catalogue response requires snapshot_version")
        allowed_reasons = {
            CatalogStatus.NO_MATCH: {
                CatalogReason.NO_CANDIDATES,
                CatalogReason.CUISINE_NO_MATCH,
                CatalogReason.PREFERENCE_NO_MATCH,
            },
            CatalogStatus.STALE: {
                CatalogReason.STALE_CUISINE,
                CatalogReason.STALE_SNAPSHOT,
            },
            CatalogStatus.UNAVAILABLE: {CatalogReason.CATALOGUE_UNAVAILABLE},
        }
        if self.status in allowed_reasons and self.reason not in allowed_reasons[self.status]:
            raise ValueError(f"{self.status.value} response requires a matching reason")
        if self.snapshot_version is not None and any(
            candidate.snapshot_version != self.snapshot_version
            for candidate in self.candidates
        ):
            raise ValueError("candidate snapshot must match response snapshot_version")
        return self

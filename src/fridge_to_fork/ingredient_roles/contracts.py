"""Contracts, constants, and cache-key rules for Feature 9 ingredient roles."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from ..ingredient_search.contracts import IngredientRole, RoleReviewStatus

# Owner-approved F9-D04 thresholds and F9-D05 retry bound
APPROVED_THRESHOLD: float = 0.85
PENDING_THRESHOLD: float = 0.60
MAX_MALFORMED_RETRIES: int = 1


class ClassificationMethod(StrEnum):
    LLM = "llm"
    MANUAL_REVIEW = "manual_review"


class ReviewDecisionAction(StrEnum):
    APPROVE = "approve"
    REJECT = "reject"


class ClassifierInput(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    source_srno: str = Field(min_length=1)
    dish_name: str = Field(min_length=1)
    canonical_ingredients: tuple[str, ...] = Field(min_length=1)


class DraftIngredientLabel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    canonical_name: str = Field(min_length=1)
    role: IngredientRole
    confidence: float = Field(ge=0.0, le=1.0)


class EvaluatedIngredientLabel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    canonical_name: str = Field(min_length=1)
    role: IngredientRole | None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    review_status: RoleReviewStatus
    reason: str | None = None


class SavedIngredientRole(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    snapshot_version: str
    source_srno: str
    canonical_name: str
    role: IngredientRole | None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    method: ClassificationMethod
    classifier_version: str
    review_status: RoleReviewStatus
    run_id: str
    source_run_id: str
    cache_key: str
    reviewer: str | None = None
    updated_at: datetime


class ReviewDecision(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    source_srno: str = Field(min_length=1)
    canonical_name: str = Field(min_length=1)
    action: ReviewDecisionAction
    role: IngredientRole
    reviewer: str = Field(min_length=1)


class DryRunSummary(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    snapshot_version: str
    classifier_version: str
    eligible_recipes: int
    already_classified_recipes: int
    cache_hit_recipes: int
    expected_provider_calls: int


class ClassificationRunSummary(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    run_id: str
    snapshot_version: str
    classifier_version: str
    eligible_recipes: int
    completed_recipes: int
    incomplete_recipes: int
    fully_approved_recipes: int
    cache_hit_recipes: int
    provider_calls: int
    approved_label_count: int
    pending_label_count: int
    rejected_label_count: int
    report_path: str


def normalize_for_cache(value: str) -> str:
    return " ".join(value.strip().casefold().split())


def compute_role_cache_key(
    classifier_version: str,
    dish_name: str,
    canonical_ingredients: tuple[str, ...],
) -> str:
    payload = {
        "classifier_version": classifier_version.strip(),
        "dish_name": normalize_for_cache(dish_name),
        "ingredients": [normalize_for_cache(item) for item in canonical_ingredients],
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()

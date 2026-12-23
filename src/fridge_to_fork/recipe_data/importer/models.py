"""Typed request, report, and manifest models for recipe-data imports."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ImportRunStatus(StrEnum):
    BUILDING = "building"
    VALIDATED = "validated"
    APPROVED = "approved"
    PROMOTED = "promoted"
    REJECTED = "rejected"


class SnapshotReviewStatus(StrEnum):
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    PROMOTED = "promoted"
    REJECTED = "rejected"


class Severity(StrEnum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class BundlePaths(BaseModel):
    """The six read-only input files used to stage a recipe snapshot."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    source_recipes: Path
    recipes_with_nutrients: Path
    recipes_with_calories: Path
    ingredient_grams: Path
    ingredient_nutrients: Path
    kcal_cache: Path


class BundleExpectation(BaseModel):
    """Optional manifest supplied by an operator to detect mixed bundles."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    bundle_version: str
    transform_version: str
    mapping_version: str
    input_hashes: dict[str, str]
    row_counts: dict[str, int]


class ImportRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    snapshot_version: str = Field(min_length=1)
    bundle: BundlePaths
    source_bundle_version: str = Field(min_length=1)
    transform_version: str = Field(min_length=1)
    mapping_version: str = Field(min_length=1)
    report_root: Path = Path("recipe-data/reports")
    expected: BundleExpectation | None = None

    @field_validator("snapshot_version")
    @classmethod
    def validate_snapshot_version(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("snapshot_version must not be blank")
        if cleaned in {".", ".."} or any(
            char in cleaned for char in ("/", "\\", "\x00")
        ):
            raise ValueError("snapshot_version must be a single safe path segment")
        return cleaned

    @field_validator(
        "source_bundle_version", "transform_version", "mapping_version"
    )
    @classmethod
    def validate_version_label(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("version labels must not be blank")
        return cleaned


class QualityFinding(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    code: str
    severity: Severity
    message: str
    examples: tuple[str, ...] = ()


class ImportSummary(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    source_rows: int = 0
    accepted_rows: int = 0
    rejected_rows: int = 0
    ingredient_matching_eligible_rows: int = 0
    missing_translation_rows: int = 0
    duplicate_title_groups: int = 0
    ingredient_line_count: int = 0
    nutrition_export_rows: int = 0
    calorie_export_rows: int = 0
    nutrient_mapping_rows: int = 0


class MissingTranslationRecipe(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    source_srno: str
    recipe_name: str
    excluded_from_ingredient_matching: bool = True
    reason: str = "missing_translated_ingredients"


class DuplicateTitle(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    title: str
    count: int
    source_srnos: tuple[str, ...]


class UnitOutlier(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    source_srno: str
    line_no: int
    ingredient_name: str
    raw_text: str
    grams: float
    reason: str


class NutritionCompleteness(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    recipes: int = 0
    calories_complete: int = 0
    calories_incomplete: int = 0
    calories_missing: int = 0
    missing_calories_per_serving: int = 0
    macro_check_ok: int = 0
    macro_check_mismatch: int = 0
    macro_check_blank: int = 0
    very_low_calories: int = 0
    very_high_calories: int = 0
    max_calories_per_serving: float | None = None


class HighImpactMapping(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    ingredient_name: str
    review_status: str
    matched_description: str | None = None
    fdc_id: str | None = None
    data_type: str | None = None
    match_score: float | None = None
    affected_recipe_count: int = 0
    total_grams: float = 0.0


class MappingReview(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    total_mappings: int = 0
    approved: int = 0
    pending_review: int = 0
    unmatched: int = 0
    rules: int = 0
    high_impact: tuple[HighImpactMapping, ...] = ()


class QualityReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    snapshot_version: str
    source_bundle_version: str
    transform_version: str
    mapping_version: str
    status: ImportRunStatus
    generated_at: datetime
    summary: ImportSummary
    findings: tuple[QualityFinding, ...] = ()
    missing_translation_recipes: tuple[MissingTranslationRecipe, ...] = ()
    duplicate_titles: tuple[DuplicateTitle, ...] = ()
    conversion_status_counts: dict[str, int] = Field(default_factory=dict)
    unit_outliers: tuple[UnitOutlier, ...] = ()
    nutrition_completeness: NutritionCompleteness | None = None
    mapping_review: MappingReview | None = None


class ReportPaths(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    json_report: Path
    markdown_report: Path
    manifest: Path


class ImportManifest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    run_id: str
    snapshot_version: str
    status: ImportRunStatus
    input_hashes: dict[str, str]
    output_hashes: dict[str, str] = Field(default_factory=dict)
    source_bundle_version: str
    transform_version: str
    mapping_version: str
    expected_rows: int
    accepted_rows: int
    rejected_rows: int
    report_path: str
    approved_by: str | None = None
    created_at: datetime | None = None


class StageImportResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", arbitrary_types_allowed=True)

    status: ImportRunStatus
    report: QualityReport
    report_paths: ReportPaths
    manifest: ImportManifest


class ImportRunRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    run_id: str
    snapshot_version: str
    status: ImportRunStatus
    input_hashes: dict[str, str]
    output_hashes: dict[str, str]
    source_bundle_version: str
    transform_version: str
    mapping_version: str
    expected_rows: int
    accepted_rows: int
    rejected_rows: int
    report_path: str
    approved_by: str | None = None
    approved_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    report: dict[str, Any] = Field(default_factory=dict)


class SnapshotRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    snapshot_version: str
    source_hash: str
    source_bundle_version: str
    transform_version: str
    mapping_version: str
    import_run_id: str
    recipe_count: int
    ingredient_line_count: int
    review_status: SnapshotReviewStatus
    created_at: datetime


class ActiveSnapshotRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    snapshot_version: str
    changed_by: str
    changed_at: datetime


class RecipeRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    snapshot_version: str
    recipe_id: str
    source_srno: str
    recipe_name: str
    translated_recipe_name: str
    ingredients_raw: str
    translated_ingredients: str
    prep_time_mins: str
    cook_time_mins: str
    total_time_mins: str
    servings: int
    cuisine: str
    course: str
    diet: str
    instructions: str
    translated_instructions: str
    source_url: str
    translation_status: str
    ingredient_matching_eligible: bool


class IngredientLineRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    snapshot_version: str
    recipe_id: str
    source_srno: str
    line_no: int
    raw_text: str
    ingredient_name: str
    synonyms: str
    qty: float | None = None
    unit: str = ""
    grams: float | None = None
    conversion_status: str = ""

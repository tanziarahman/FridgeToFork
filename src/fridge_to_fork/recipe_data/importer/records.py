"""Validated intermediate records used while staging an import run."""

from __future__ import annotations

from dataclasses import dataclass

from .models import (
    ImportManifest,
    ImportRunStatus,
    IngredientLineRecord,
    QualityReport,
    RecipeRecord,
    ReportPaths,
)


@dataclass(frozen=True)
class RecipeNutrition:
    source_srno: str
    recipe_name: str
    calories_per_serving: float | None
    calories_complete: str
    macro_check: str


@dataclass(frozen=True)
class CalorieExport:
    source_srno: str
    recipe_name: str
    calories_per_serving: float | None


@dataclass(frozen=True)
class NutrientMapping:
    name: str
    matched_description: str
    fdc_id: str
    data_type: str
    match_score: float | None
    query: str
    total_grams: float | None
    nutrients_per_100g: dict[str, float | None]
    review_status: str


@dataclass(frozen=True)
class PreparedImport:
    status: ImportRunStatus
    report: QualityReport
    manifest: ImportManifest
    report_paths: ReportPaths
    recipes: tuple[RecipeRecord, ...]
    ingredient_lines: tuple[IngredientLineRecord, ...]
    recipe_nutrition: tuple[RecipeNutrition, ...]
    nutrient_mappings: tuple[NutrientMapping, ...]
    input_hashes: dict[str, str]
    row_counts: dict[str, int]

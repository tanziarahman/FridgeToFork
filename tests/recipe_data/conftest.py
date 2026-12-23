from __future__ import annotations

import csv
import hashlib
import json
import os
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

import psycopg
import pytest
from psycopg.conninfo import make_conninfo

from fridge_to_fork.recipe_data.importer import BundlePaths, ImportRequest
from fridge_to_fork.recipe_data.importer.models import BundleExpectation

SOURCE_HEADERS = [
    "Srno", "RecipeName", "TranslatedRecipeName", "Ingredients",
    "TranslatedIngredients", "PrepTimeInMins", "CookTimeInMins",
    "TotalTimeInMins", "Servings", "Cuisine", "Course", "Diet",
    "Instructions", "TranslatedInstructions", "URL",
]
NUTRIENT_HEADERS = [
    "Srno", "RecipeName", "calories_per_serving", "calories_complete",
    "macro_check",
]
CALORIE_HEADERS = ["Srno", "RecipeName", "calories_per_serving"]
GRAM_HEADERS = [
    "Srno", "line_no", "raw", "name", "synonyms", "qty", "unit", "grams",
    "status",
]
PER_100G = [
    "kcal_per_100g", "protein_g_per_100g", "fat_g_per_100g",
    "carbs_g_per_100g", "fiber_g_per_100g", "sugars_g_per_100g",
    "saturated_fat_g_per_100g", "cholesterol_mg_per_100g",
    "sodium_mg_per_100g", "potassium_mg_per_100g", "calcium_mg_per_100g",
    "iron_mg_per_100g", "magnesium_mg_per_100g", "phosphorus_mg_per_100g",
    "zinc_mg_per_100g", "vitamin_c_mg_per_100g", "vitamin_a_ug_per_100g",
]
INGREDIENT_NUTRIENT_HEADERS = [
    "name", *PER_100G, "matched", "score", "data_type", "query", "fdc_id",
    "total_g",
]


def _csv(path: Path, headers: Sequence[str], rows: Sequence[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=list(headers), extrasaction="ignore",
            lineterminator="\n",
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _nutrient_row(
    name: str, *, matched: str = "", fdc_id: str = "", data_type: str = "",
    score: float = 0.0, query: str | None = None, kcal: str = "",
    total_g: str = "0",
) -> dict[str, str]:
    row = {field: "" for field in PER_100G}
    row.update(
        name=name, matched=matched, score=str(score), data_type=data_type,
        query=name if query is None else query, fdc_id=fdc_id,
        kcal_per_100g=kcal, total_g=total_g,
    )
    return row


def default_nutrient_rows() -> list[dict[str, str]]:
    return [
        _nutrient_row(
            "chicken",
            matched="Chicken, broilers or fryers, meat only, raw",
            fdc_id="171052", data_type="SR Legacy", score=0.79,
            query="chicken, broilers or fryers, meat only, raw", kcal="119.0",
            total_g="1000.0",
        ),
        _nutrient_row(
            "mystery root", matched="", fdc_id="", data_type="",
            score=0.0, query="mystery root", kcal="", total_g="500.0",
        ),
        _nutrient_row(
            "water", matched="no calories", fdc_id="", data_type="rule",
            score=1.0, query="", kcal="0.0", total_g="50.0",
        ),
        _nutrient_row(
            "tomato", matched="Tomatoes, raw", fdc_id="321360",
            data_type="SR Legacy", score=0.95, query="tomatoes, raw",
            kcal="18.0", total_g="200.0",
        ),
    ]


def cache_from_rows(rows: Sequence[Mapping[str, str]]) -> dict[str, dict[str, Any]]:
    cache: dict[str, dict[str, Any]] = {}
    for row in rows:
        cache[row["name"]] = {
            key: row.get(key, "") for key in ["name", "matched", *PER_100G, "score",
                                              "data_type", "query", "fdc_id"]
        }
    return cache


@dataclass(frozen=True)
class WrittenBundle:
    paths: BundlePaths
    request: ImportRequest
    hashes: dict[str, str]
    row_counts: dict[str, int]
    root: Path


class BundleBuilder:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.source_headers = list(SOURCE_HEADERS)

    def default_source_rows(self) -> list[dict[str, str]]:
        common = {
            "PrepTimeInMins": "5", "CookTimeInMins": "10",
            "TotalTimeInMins": "15", "Servings": "2", "Cuisine": "Indian",
            "Course": "Main Course", "Diet": "Vegetarian",
            "Instructions": "Cook it", "TranslatedInstructions": "Cook it",
        }
        return [
            {**common, "Srno": "1", "RecipeName": "Tomato Soup",
             "TranslatedRecipeName": "Tomato Soup",
             "Ingredients": "2 tomatoes, 1 onion",
             "TranslatedIngredients": "2 tomatoes, 1 onion",
             "URL": "https://example.test/tomato-soup"},
            {**common, "Srno": "2", "RecipeName": "Chicken Rice",
             "TranslatedRecipeName": "Chicken Rice",
             "Ingredients": "1 onion, 1 cup rice",
             "TranslatedIngredients": "1 onion, 1 cup rice",
             "URL": "https://example.test/chicken-rice"},
            {**common, "Srno": "3", "RecipeName": "Mystery Dish",
             "TranslatedRecipeName": "Mystery Dish", "Ingredients": "",
             "TranslatedIngredients": "",
             "URL": "https://example.test/mystery-dish"},
        ]

    def default_nutrition_rows(self) -> list[dict[str, str]]:
        return [
            {"Srno": "1", "RecipeName": "Tomato Soup",
             "calories_per_serving": "120.0", "calories_complete": "True",
             "macro_check": "ok"},
            {"Srno": "2", "RecipeName": "Chicken Rice",
             "calories_per_serving": "450.0", "calories_complete": "True",
             "macro_check": "ok"},
        ]

    def default_nutrient_rows(self) -> list[dict[str, str]]:
        return default_nutrient_rows()

    def default_gram_rows(self) -> list[dict[str, str]]:
        return [
            {"Srno": "1", "line_no": "1", "raw": "2 Tomatoes", "name": "tomato",
             "synonyms": "", "qty": "2", "unit": "piece", "grams": "200.0",
             "status": "ok"},
            {"Srno": "1", "line_no": "2", "raw": "1 Onion", "name": "onion",
             "synonyms": "", "qty": "1", "unit": "piece", "grams": "100.0",
             "status": "ok"},
            {"Srno": "2", "line_no": "1", "raw": "1 cup Rice", "name": "rice",
             "synonyms": "", "qty": "1", "unit": "cup", "grams": "150.0",
             "status": "ok"},
            {"Srno": "2", "line_no": "2", "raw": "100 g Chicken",
             "name": "chicken", "synonyms": "", "qty": "100", "unit": "g",
             "grams": "100.0", "status": "ok"},
            {"Srno": "2", "line_no": "3", "raw": "1 mystery root",
             "name": "mystery root", "synonyms": "", "qty": "1",
             "unit": "piece", "grams": "50.0", "status": "assumed"},
            {"Srno": "2", "line_no": "4", "raw": "1 cup water", "name": "water",
             "synonyms": "", "qty": "1", "unit": "cup", "grams": "250.0",
             "status": "ok"},
        ]

    def write(
        self, *, snapshot_version: str = "snap-001",
        source_rows: Sequence[Mapping[str, str]] | None = None,
        source_headers: Sequence[str] | None = None,
        source_text: str | None = None, source_bytes: bytes | None = None,
        nutrition_rows: Sequence[Mapping[str, str]] | None = None,
        calorie_rows: Sequence[Mapping[str, str]] | None = None,
        gram_rows: Sequence[Mapping[str, str]] | None = None,
        nutrient_rows: Sequence[Mapping[str, str]] | None = None,
        cache: Mapping[str, Any] | None = None,
        source_bundle_version: str = "bundle-2026-12",
        transform_version: str = "transform-v1",
        mapping_version: str = "usda-map-v1",
        report_root: Path | None = None,
        expected: BundleExpectation | None = None,
    ) -> WrittenBundle:
        if source_rows is None:
            source_rows = self.default_source_rows()
        if nutrition_rows is None:
            nutrition_rows = self.default_nutrition_rows()
        if gram_rows is None:
            gram_rows = self.default_gram_rows()
        if nutrient_rows is None:
            nutrient_rows = default_nutrient_rows()
        if calorie_rows is None:
            calorie_rows = [
                {"Srno": row["Srno"], "RecipeName": row.get("RecipeName", ""),
                 "calories_per_serving": row["calories_per_serving"]}
                for row in nutrition_rows
            ]
        if cache is None:
            cache = cache_from_rows(nutrient_rows)

        project = self.root / "recipe-data"
        project.mkdir(parents=True, exist_ok=True)
        source_path = project / "IndianFoodDatasetCSV.csv"
        if source_bytes is not None:
            source_path.write_bytes(source_bytes)
        elif source_text is not None:
            source_path.write_text(source_text, encoding="utf-8", newline="")
        else:
            _csv(source_path, source_headers or SOURCE_HEADERS, source_rows)
        derived = project / "recipe_project"
        _csv(derived / "recipes_with_nutrients.csv", NUTRIENT_HEADERS,
             nutrition_rows)
        _csv(derived / "recipes_with_calories.csv", CALORIE_HEADERS,
             calorie_rows)
        _csv(derived / "recipe_ingredients_grams.csv", GRAM_HEADERS, gram_rows)
        _csv(derived / "ingredient_nutrients.csv",
             INGREDIENT_NUTRIENT_HEADERS, nutrient_rows)
        (derived / "kcal_cache.json").write_text(
            json.dumps(cache, indent=2), encoding="utf-8",
        )
        paths = BundlePaths(
            source_recipes=source_path,
            recipes_with_nutrients=derived / "recipes_with_nutrients.csv",
            recipes_with_calories=derived / "recipes_with_calories.csv",
            ingredient_grams=derived / "recipe_ingredients_grams.csv",
            ingredient_nutrients=derived / "ingredient_nutrients.csv",
            kcal_cache=derived / "kcal_cache.json",
        )
        hashes = {
            "source_recipes": _sha256(source_path),
            "recipes_with_nutrients": _sha256(paths.recipes_with_nutrients),
            "recipes_with_calories": _sha256(paths.recipes_with_calories),
            "ingredient_grams": _sha256(paths.ingredient_grams),
            "ingredient_nutrients": _sha256(paths.ingredient_nutrients),
            "kcal_cache": _sha256(paths.kcal_cache),
        }
        row_counts = {
            "source_recipes": len(source_rows),
            "recipes_with_nutrients": len(nutrition_rows),
            "recipes_with_calories": len(calorie_rows),
            "ingredient_grams": len(gram_rows),
            "ingredient_nutrients": len(nutrient_rows),
            "kcal_cache": len(cache),
        }
        request = ImportRequest(
            snapshot_version=snapshot_version,
            bundle=paths,
            source_bundle_version=source_bundle_version,
            transform_version=transform_version,
            mapping_version=mapping_version,
            report_root=report_root or self.root / "reports",
            expected=expected,
        )
        return WrittenBundle(paths, request, hashes, row_counts, self.root)

    def expectation(self, written: WrittenBundle, **overrides: Any) -> BundleExpectation:
        data: dict[str, Any] = {
            "bundle_version": written.request.source_bundle_version,
            "transform_version": written.request.transform_version,
            "mapping_version": written.request.mapping_version,
            "input_hashes": dict(written.hashes),
            "row_counts": dict(written.row_counts),
        }
        data.update(overrides)
        return BundleExpectation(**data)


@pytest.fixture
def bundle_builder(tmp_path: Path) -> BundleBuilder:
    return BundleBuilder(tmp_path)


@pytest.fixture
def isolated_database_url():
    base_url = os.environ["DATABASE_URL"]
    schema = f"recipe_data_test_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(base_url, autocommit=True) as admin:
        admin.execute(f'CREATE SCHEMA "{schema}"')
    try:
        yield make_conninfo(base_url, options=f"-c search_path={schema}")
    finally:
        with psycopg.connect(base_url, autocommit=True) as admin:
            admin.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')

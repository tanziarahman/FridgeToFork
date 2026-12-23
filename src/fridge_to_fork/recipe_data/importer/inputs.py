"""Read-only input loading for recipe-data snapshots."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .models import BundlePaths, QualityFinding, Severity

SOURCE_HEADERS = (
    "Srno",
    "RecipeName",
    "TranslatedRecipeName",
    "Ingredients",
    "TranslatedIngredients",
    "PrepTimeInMins",
    "CookTimeInMins",
    "TotalTimeInMins",
    "Servings",
    "Cuisine",
    "Course",
    "Diet",
    "Instructions",
    "TranslatedInstructions",
    "URL",
)

NUTRIENT_EXPORT_HEADERS = (
    "Srno",
    "RecipeName",
    "calories_per_serving",
    "calories_complete",
    "macro_check",
)

CALORIE_EXPORT_HEADERS = ("Srno", "RecipeName", "calories_per_serving")

GRAM_EXPORT_HEADERS = (
    "Srno",
    "line_no",
    "raw",
    "name",
    "synonyms",
    "qty",
    "unit",
    "grams",
    "status",
)

NUTRIENTS_PER_100G_FIELDS = (
    "kcal_per_100g",
    "protein_g_per_100g",
    "fat_g_per_100g",
    "carbs_g_per_100g",
    "fiber_g_per_100g",
    "sugars_g_per_100g",
    "saturated_fat_g_per_100g",
    "cholesterol_mg_per_100g",
    "sodium_mg_per_100g",
    "potassium_mg_per_100g",
    "calcium_mg_per_100g",
    "iron_mg_per_100g",
    "magnesium_mg_per_100g",
    "phosphorus_mg_per_100g",
    "zinc_mg_per_100g",
    "vitamin_c_mg_per_100g",
    "vitamin_a_ug_per_100g",
)

INGREDIENT_NUTRIENT_HEADERS = (
    "name",
    *NUTRIENTS_PER_100G_FIELDS,
    "matched",
    "score",
    "data_type",
    "query",
    "fdc_id",
    "total_g",
)

INPUT_LABELS = (
    "source_recipes",
    "recipes_with_nutrients",
    "recipes_with_calories",
    "ingredient_grams",
    "ingredient_nutrients",
    "kcal_cache",
)


@dataclass(frozen=True)
class ParsedTable:
    label: str
    headers: tuple[str, ...] = ()
    rows: tuple[tuple[int, dict[str, str]], ...] = ()
    total_rows: int = 0
    malformed_rows: int = 0
    read_ok: bool = False
    schema_valid: bool = False


def input_path_map(bundle: BundlePaths) -> dict[str, Path]:
    return {
        "source_recipes": bundle.source_recipes,
        "recipes_with_nutrients": bundle.recipes_with_nutrients,
        "recipes_with_calories": bundle.recipes_with_calories,
        "ingredient_grams": bundle.ingredient_grams,
        "ingredient_nutrients": bundle.ingredient_nutrients,
        "kcal_cache": bundle.kcal_cache,
    }


def read_input_blobs(
    bundle: BundlePaths, findings: list[QualityFinding]
) -> tuple[dict[str, bytes], dict[str, str]]:
    blobs: dict[str, bytes] = {}
    hashes: dict[str, str] = {}
    for label, path in input_path_map(bundle).items():
        if not path.is_file():
            hashes[label] = ""
            findings.append(
                QualityFinding(
                    code="missing_input_file",
                    severity=Severity.ERROR,
                    message=f"{label}: missing input file {path}",
                    examples=(label, str(path)),
                )
            )
            continue
        try:
            blob = path.read_bytes()
        except OSError as exc:
            hashes[label] = ""
            findings.append(
                QualityFinding(
                    code="input_read_error",
                    severity=Severity.ERROR,
                    message=f"{label}: unable to read input file: {exc}",
                    examples=(label, str(path)),
                )
            )
            continue
        blobs[label] = blob
        hashes[label] = hashlib.sha256(blob).hexdigest()
    return blobs, hashes


def parse_csv_blob(
    label: str,
    blob: bytes | None,
    required_headers: tuple[str, ...],
    findings: list[QualityFinding],
) -> ParsedTable:
    if blob is None:
        return ParsedTable(label=label)
    try:
        text = blob.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        findings.append(
            QualityFinding(
                code="encoding_error",
                severity=Severity.ERROR,
                message=(
                    f"{label}: input is not valid UTF-8 "
                    f"(byte offset {exc.start})"
                ),
                examples=(label,),
            )
        )
        return ParsedTable(label=label)

    try:
        raw_rows = list(csv.reader(io.StringIO(text, newline="")))
    except csv.Error as exc:
        findings.append(
            QualityFinding(
                code="malformed_row",
                severity=Severity.ERROR,
                message=f"{label}: CSV parser error: {exc}",
                examples=(label,),
            )
        )
        return ParsedTable(label=label, read_ok=True)

    if not raw_rows:
        findings.append(
            QualityFinding(
                code="missing_required_column",
                severity=Severity.ERROR,
                message=(
                    f"{label}: missing header row; required columns: "
                    f"{', '.join(required_headers)}"
                ),
                examples=required_headers,
            )
        )
        return ParsedTable(label=label, read_ok=True)

    headers = tuple(cell.strip() for cell in raw_rows[0])
    missing = [name for name in required_headers if name not in headers]
    if missing:
        findings.append(
            QualityFinding(
                code="missing_required_column",
                severity=Severity.ERROR,
                message=(
                    f"{label}: missing required columns: {', '.join(missing)}"
                ),
                examples=tuple(missing),
            )
        )

    records: list[tuple[int, dict[str, str]]] = []
    total_rows = 0
    malformed_rows = 0
    for line_number, raw_row in enumerate(raw_rows[1:], start=2):
        if not raw_row or all(cell.strip() == "" for cell in raw_row):
            continue
        total_rows += 1
        if len(raw_row) != len(headers):
            malformed_rows += 1
            findings.append(
                QualityFinding(
                    code="malformed_row",
                    severity=Severity.ERROR,
                    message=(
                        f"{label}: line {line_number} has {len(raw_row)} "
                        f"fields; expected {len(headers)}"
                    ),
                    examples=(
                        f"{label} line {line_number}: "
                        f"{len(raw_row)} fields (expected {len(headers)})",
                    ),
                )
            )
            continue
        records.append((line_number, dict(zip(headers, raw_row, strict=True))))

    return ParsedTable(
        label=label,
        headers=headers,
        rows=tuple(records),
        total_rows=total_rows,
        malformed_rows=malformed_rows,
        read_ok=True,
        schema_valid=not missing,
    )


def parse_cache_blob(
    blob: bytes | None, findings: list[QualityFinding]
) -> dict[str, Any] | None:
    if blob is None:
        return None
    try:
        text = blob.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        findings.append(
            QualityFinding(
                code="encoding_error",
                severity=Severity.ERROR,
                message=(
                    "kcal_cache: input is not valid UTF-8 "
                    f"(byte offset {exc.start})"
                ),
                examples=("kcal_cache",),
            )
        )
        return None
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        findings.append(
            QualityFinding(
                code="invalid_cache_json",
                severity=Severity.ERROR,
                message=(
                    f"kcal_cache: invalid JSON at line {exc.lineno}, "
                    f"column {exc.colno}: {exc.msg}"
                ),
                examples=("kcal_cache",),
            )
        )
        return None
    if not isinstance(parsed, dict):
        findings.append(
            QualityFinding(
                code="invalid_cache_json",
                severity=Severity.ERROR,
                message="kcal_cache: top-level JSON value must be an object",
                examples=("kcal_cache",),
            )
        )
        return None
    return parsed

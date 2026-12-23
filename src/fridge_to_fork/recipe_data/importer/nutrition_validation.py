"""Derived export reconciliation and nutrition completeness checks."""

from __future__ import annotations

from collections import Counter
from typing import Any

from .common import (
    clean_text,
    evidence_finding,
    normalise_text,
    optional_decimal,
    optional_float,
)
from .inputs import NUTRIENTS_PER_100G_FIELDS, ParsedTable
from .models import (
    IngredientLineRecord,
    NutritionCompleteness,
    QualityFinding,
    RecipeRecord,
    Severity,
)
from .records import CalorieExport, NutrientMapping, RecipeNutrition


def parse_recipe_nutrition(
    table: ParsedTable,
) -> tuple[list[RecipeNutrition], NutritionCompleteness | None]:
    if not table.read_ok or not table.schema_valid:
        return [], None
    records = [
        RecipeNutrition(
            source_srno=clean_text(row.get("Srno")),
            recipe_name=clean_text(row.get("RecipeName")),
            calories_per_serving=optional_float(row.get("calories_per_serving")),
            calories_complete=clean_text(row.get("calories_complete")),
            macro_check=clean_text(row.get("macro_check")),
        )
        for _, row in table.rows
    ]
    complete = incomplete = missing_status = missing_values = 0
    macro_ok = macro_mismatch = macro_blank = low = high = 0
    numeric_values: list[float] = []
    for record in records:
        status = record.calories_complete.casefold()
        if not status:
            missing_status += 1
        elif status in {"true", "1", "yes"}:
            complete += 1
        else:
            incomplete += 1
        value = record.calories_per_serving
        if value is None:
            missing_values += 1
        else:
            numeric_values.append(value)
            if value < 50.0:
                low += 1
            if value > 1500.0:
                high += 1
        macro = record.macro_check.casefold()
        if not macro:
            macro_blank += 1
        elif macro == "ok":
            macro_ok += 1
        else:
            macro_mismatch += 1
    return records, NutritionCompleteness(
        recipes=len(records),
        calories_complete=complete,
        calories_incomplete=incomplete,
        calories_missing=missing_status,
        missing_calories_per_serving=missing_values,
        macro_check_ok=macro_ok,
        macro_check_mismatch=macro_mismatch,
        macro_check_blank=macro_blank,
        very_low_calories=low,
        very_high_calories=high,
        max_calories_per_serving=max(numeric_values) if numeric_values else None,
    )


def parse_calorie_export(table: ParsedTable) -> list[CalorieExport]:
    if not table.read_ok or not table.schema_valid:
        return []
    return [
        CalorieExport(
            source_srno=clean_text(row.get("Srno")),
            recipe_name=clean_text(row.get("RecipeName")),
            calories_per_serving=optional_float(row.get("calories_per_serving")),
        )
        for _, row in table.rows
    ]


def compare_calorie_export(
    nutrition_records: list[RecipeNutrition],
    calorie_records: list[CalorieExport],
    findings: list[QualityFinding],
) -> None:
    examples: list[str] = []
    nutrition_ids = Counter(row.source_srno for row in nutrition_records)
    calorie_ids = Counter(row.source_srno for row in calorie_records)
    for srno in sorted(set(nutrition_ids) | set(calorie_ids)):
        left = nutrition_ids.get(srno, 0)
        right = calorie_ids.get(srno, 0)
        if left != right:
            examples.append(
                f"Srno {srno!r}: nutrient rows={left} calorie rows={right}"
            )
    nutrition_by_id = {row.source_srno: row for row in nutrition_records}
    calorie_by_id = {row.source_srno: row for row in calorie_records}
    for srno in sorted(set(nutrition_by_id) & set(calorie_by_id)):
        nutrient_value = optional_decimal(
            nutrition_by_id[srno].calories_per_serving
        )
        calorie_value = optional_decimal(calorie_by_id[srno].calories_per_serving)
        if nutrient_value != calorie_value:
            examples.append(
                f"Srno {srno}: nutrient calories={nutrient_value!r} "
                f"calorie export={calorie_value!r}"
            )
    finding = evidence_finding(
        "calorie_export_mismatch",
        "recipes_with_calories.csv differs from recipes_with_nutrients.csv",
        examples,
        severity=Severity.ERROR,
    )
    if finding is not None:
        findings.append(finding)


def _coverage_examples(
    label: str,
    actual_ids: list[str],
    expected_ids: set[str],
) -> list[str]:
    examples: list[str] = []
    counts = Counter(actual_ids)
    actual = set(counts)
    missing = sorted(expected_ids - actual)
    extra = sorted(actual - expected_ids)
    duplicates = sorted(name for name, count in counts.items() if count > 1)
    if missing:
        examples.append(f"{label}: missing Srno {', '.join(missing)}")
    if extra:
        examples.append(f"{label}: unexpected Srno {', '.join(extra)}")
    if duplicates:
        examples.append(f"{label}: duplicate Srno {', '.join(duplicates)}")
    return examples


def validate_derived_coverage(
    source_table: ParsedTable,
    recipes: list[RecipeRecord],
    nutrition_table: ParsedTable,
    nutrition_records: list[RecipeNutrition],
    calorie_table: ParsedTable,
    calorie_records: list[CalorieExport],
    gram_table: ParsedTable,
    gram_lines: list[IngredientLineRecord],
    findings: list[QualityFinding],
) -> None:
    if not source_table.read_ok or not source_table.schema_valid:
        return
    eligible_ids = {
        recipe.source_srno
        for recipe in recipes
        if recipe.ingredient_matching_eligible
    }
    all_source_ids = {recipe.source_srno for recipe in recipes}
    examples: list[str] = []
    if nutrition_table.read_ok and nutrition_table.schema_valid:
        examples.extend(
            _coverage_examples(
                "recipes_with_nutrients",
                [row.source_srno for row in nutrition_records],
                eligible_ids,
            )
        )
    if calorie_table.read_ok and calorie_table.schema_valid:
        examples.extend(
            _coverage_examples(
                "recipes_with_calories",
                [row.source_srno for row in calorie_records],
                eligible_ids,
            )
        )
    if gram_table.read_ok and gram_table.schema_valid:
        gram_ids = [line.source_srno for line in gram_lines]
        unexpected = sorted(set(gram_ids) - all_source_ids)
        if unexpected:
            examples.append(
                "ingredient_grams: unexpected Srno " + ", ".join(unexpected)
            )
    finding = evidence_finding(
        "derived_srno_coverage",
        "derived exports do not match the eligible source Srno set",
        examples,
        severity=Severity.ERROR,
    )
    if finding is not None:
        findings.append(finding)


def compare_cache_export(
    cache: dict[str, Any] | None,
    mappings: list[NutrientMapping],
    findings: list[QualityFinding],
) -> None:
    if cache is None:
        return
    examples: list[str] = []
    row_counts = Counter(mapping.name for mapping in mappings)
    for name, count in sorted(row_counts.items()):
        if count > 1:
            examples.append(f"ingredient_nutrients: duplicate name {name!r} ({count})")
    cache_keys = {str(key) for key in cache}
    row_keys = set(row_counts)
    for name in sorted(row_keys - cache_keys):
        examples.append(f"name {name!r} exists in export but not kcal_cache")
    for name in sorted(cache_keys - row_keys):
        examples.append(f"name {name!r} exists in kcal_cache but not export")

    for mapping in mappings:
        entry = cache.get(mapping.name)
        if not isinstance(entry, dict):
            continue
        scalar_checks = (
            ("matched", mapping.matched_description),
            ("fdc_id", mapping.fdc_id),
            ("data_type", mapping.data_type),
            ("query", mapping.query),
        )
        for key, export_value in scalar_checks:
            cache_value = entry.get(key)
            if key == "fdc_id":
                differs = optional_decimal(
                    cache_value
                ) != optional_decimal(export_value)
            else:
                differs = normalise_text(cache_value) != normalise_text(export_value)
            if differs:
                examples.append(
                    f"{mapping.name}.{key}: cache={cache_value!r} "
                    f"export={export_value!r}"
                )
        if optional_decimal(entry.get("score")) != optional_decimal(
            mapping.match_score
        ):
            examples.append(
                f"{mapping.name}.score: cache={entry.get('score')!r} "
                f"export={mapping.match_score!r}"
            )
        for field in NUTRIENTS_PER_100G_FIELDS:
            if optional_decimal(entry.get(field)) != optional_decimal(
                mapping.nutrients_per_100g.get(field)
            ):
                examples.append(
                    f"{mapping.name}.{field}: cache={entry.get(field)!r} "
                    f"export={mapping.nutrients_per_100g.get(field)!r}"
                )
    finding = evidence_finding(
        "cache_export_mismatch",
        "kcal_cache.json differs from ingredient_nutrients.csv",
        examples,
        severity=Severity.ERROR,
    )
    if finding is not None:
        findings.append(finding)

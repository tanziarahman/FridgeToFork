"""Validate read-only recipe-data inputs and build the quality report."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import datetime, timezone

from .common import evidence_finding
from .ingredient_validation import (
    build_mapping_review,
    build_unit_outliers,
    parse_gram_lines,
    parse_nutrient_mappings,
)
from .inputs import (
    CALORIE_EXPORT_HEADERS,
    GRAM_EXPORT_HEADERS,
    INGREDIENT_NUTRIENT_HEADERS,
    NUTRIENT_EXPORT_HEADERS,
    SOURCE_HEADERS,
    parse_cache_blob,
    parse_csv_blob,
    read_input_blobs,
)
from .models import (
    BundleExpectation,
    ImportManifest,
    ImportRequest,
    ImportRunStatus,
    ImportSummary,
    QualityFinding,
    QualityReport,
    ReportPaths,
    Severity,
)
from .nutrition_validation import (
    compare_cache_export,
    compare_calorie_export,
    parse_calorie_export,
    parse_recipe_nutrition,
    validate_derived_coverage,
)
from .records import PreparedImport
from .source_validation import parse_source_recipes


def _validate_expected_manifest(
    request: ImportRequest,
    expected: BundleExpectation,
    input_hashes: dict[str, str],
    row_counts: dict[str, int],
    findings: list[QualityFinding],
) -> None:
    version_checks = (
        (
            "bundle_version_mismatch",
            "source bundle version differs from the bundle manifest",
            expected.bundle_version,
            request.source_bundle_version,
        ),
        (
            "transform_version_mismatch",
            "transform version differs from the bundle manifest",
            expected.transform_version,
            request.transform_version,
        ),
        (
            "mapping_version_mismatch",
            "mapping version differs from the bundle manifest",
            expected.mapping_version,
            request.mapping_version,
        ),
    )
    for code, message, expected_value, actual_value in version_checks:
        if expected_value != actual_value:
            findings.append(
                QualityFinding(
                    code=code,
                    severity=Severity.ERROR,
                    message=message,
                    examples=(
                        f"expected={expected_value!r} actual={actual_value!r}",
                    ),
                )
            )

    hash_keys = sorted(set(input_hashes) | set(expected.input_hashes))
    hash_examples = [
        f"{key}: expected={expected.input_hashes.get(key)!r} "
        f"actual={input_hashes.get(key)!r}"
        for key in hash_keys
        if expected.input_hashes.get(key) != input_hashes.get(key)
    ]
    hash_finding = evidence_finding(
        "hash_mismatch",
        "one or more input hashes differ from the bundle manifest",
        hash_examples,
        severity=Severity.ERROR,
    )
    if hash_finding is not None:
        findings.append(hash_finding)

    count_keys = sorted(set(row_counts) | set(expected.row_counts))
    count_examples = [
        f"{key}: expected={expected.row_counts.get(key)!r} "
        f"actual={row_counts.get(key)!r}"
        for key in count_keys
        if expected.row_counts.get(key) != row_counts.get(key)
    ]
    count_finding = evidence_finding(
        "row_count_mismatch",
        "one or more input row counts differ from the bundle manifest",
        count_examples,
        severity=Severity.ERROR,
    )
    if count_finding is not None:
        findings.append(count_finding)


def validate_import(request: ImportRequest) -> PreparedImport:
    findings: list[QualityFinding] = []
    blobs, input_hashes = read_input_blobs(request.bundle, findings)
    source_table = parse_csv_blob(
        "source_recipes", blobs.get("source_recipes"), SOURCE_HEADERS, findings
    )
    nutrition_table = parse_csv_blob(
        "recipes_with_nutrients",
        blobs.get("recipes_with_nutrients"),
        NUTRIENT_EXPORT_HEADERS,
        findings,
    )
    calorie_table = parse_csv_blob(
        "recipes_with_calories",
        blobs.get("recipes_with_calories"),
        CALORIE_EXPORT_HEADERS,
        findings,
    )
    gram_table = parse_csv_blob(
        "ingredient_grams",
        blobs.get("ingredient_grams"),
        GRAM_EXPORT_HEADERS,
        findings,
    )
    nutrient_table = parse_csv_blob(
        "ingredient_nutrients",
        blobs.get("ingredient_nutrients"),
        INGREDIENT_NUTRIENT_HEADERS,
        findings,
    )
    cache = parse_cache_blob(blobs.get("kcal_cache"), findings)

    row_counts = {
        "source_recipes": source_table.total_rows,
        "recipes_with_nutrients": nutrition_table.total_rows,
        "recipes_with_calories": calorie_table.total_rows,
        "ingredient_grams": gram_table.total_rows,
        "ingredient_nutrients": nutrient_table.total_rows,
        "kcal_cache": len(cache) if cache is not None else 0,
    }
    if request.expected is not None:
        _validate_expected_manifest(
            request, request.expected, input_hashes, row_counts, findings
        )

    recipes, missing_translations, duplicate_titles, rejected_rows = (
        parse_source_recipes(source_table, request, findings)
    )
    nutrition_records, nutrition_completeness = parse_recipe_nutrition(
        nutrition_table
    )
    calorie_records = parse_calorie_export(calorie_table)
    if (
        nutrition_table.read_ok
        and nutrition_table.schema_valid
        and calorie_table.read_ok
        and calorie_table.schema_valid
    ):
        compare_calorie_export(nutrition_records, calorie_records, findings)

    all_gram_lines = parse_gram_lines(gram_table, request.snapshot_version, findings)
    validate_derived_coverage(
        source_table,
        recipes,
        nutrition_table,
        nutrition_records,
        calorie_table,
        calorie_records,
        gram_table,
        all_gram_lines,
        findings,
    )
    eligible_ids = {
        recipe.source_srno
        for recipe in recipes
        if recipe.ingredient_matching_eligible
    }
    ingredient_lines = [
        line for line in all_gram_lines if line.source_srno in eligible_ids
    ]
    conversion_counts = dict(
        sorted(Counter(line.conversion_status for line in ingredient_lines).items())
    )
    unit_outliers = build_unit_outliers(ingredient_lines, findings)

    mappings = parse_nutrient_mappings(nutrient_table)
    compare_cache_export(cache, mappings, findings)
    mapping_review = build_mapping_review(mappings, ingredient_lines)
    if nutrition_completeness is not None and (
        nutrition_completeness.very_low_calories
        or nutrition_completeness.very_high_calories
    ):
        findings.append(
            QualityFinding(
                code="calorie_outlier",
                severity=Severity.WARNING,
                message=(
                    f"{nutrition_completeness.very_low_calories} recipe(s) below "
                    "50 kcal/serving and "
                    f"{nutrition_completeness.very_high_calories} above "
                    "1500 kcal/serving"
                ),
                examples=(),
            )
        )

    status = (
        ImportRunStatus.REJECTED
        if any(finding.severity is Severity.ERROR for finding in findings)
        else ImportRunStatus.VALIDATED
    )
    generated_at = datetime.now(timezone.utc)
    summary = ImportSummary(
        source_rows=source_table.total_rows,
        accepted_rows=len(recipes),
        rejected_rows=rejected_rows,
        ingredient_matching_eligible_rows=sum(
            1 for recipe in recipes if recipe.ingredient_matching_eligible
        ),
        missing_translation_rows=len(missing_translations),
        duplicate_title_groups=len(duplicate_titles),
        ingredient_line_count=len(ingredient_lines),
        nutrition_export_rows=len(nutrition_records),
        calorie_export_rows=len(calorie_records),
        nutrient_mapping_rows=len(mappings),
    )
    report = QualityReport(
        snapshot_version=request.snapshot_version,
        source_bundle_version=request.source_bundle_version,
        transform_version=request.transform_version,
        mapping_version=request.mapping_version,
        status=status,
        generated_at=generated_at,
        summary=summary,
        findings=tuple(findings),
        missing_translation_recipes=tuple(missing_translations),
        duplicate_titles=tuple(duplicate_titles),
        conversion_status_counts=conversion_counts,
        unit_outliers=unit_outliers,
        nutrition_completeness=nutrition_completeness,
        mapping_review=mapping_review,
    )
    report_dir = request.report_root / request.snapshot_version
    report_paths = ReportPaths(
        json_report=report_dir / "quality-report.json",
        markdown_report=report_dir / "quality-report.md",
        manifest=report_dir / "import-manifest.json",
    )
    seed = {
        "snapshot_version": request.snapshot_version,
        "source_bundle_version": request.source_bundle_version,
        "transform_version": request.transform_version,
        "mapping_version": request.mapping_version,
        "input_hashes": input_hashes,
        "expected": (
            request.expected.model_dump(mode="json")
            if request.expected is not None
            else None
        ),
    }
    run_id = "run-" + hashlib.sha256(
        json.dumps(seed, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:24]
    manifest = ImportManifest(
        run_id=run_id,
        snapshot_version=request.snapshot_version,
        status=status,
        input_hashes=input_hashes,
        source_bundle_version=request.source_bundle_version,
        transform_version=request.transform_version,
        mapping_version=request.mapping_version,
        expected_rows=source_table.total_rows,
        accepted_rows=len(recipes),
        rejected_rows=rejected_rows,
        report_path=str(report_paths.json_report),
        created_at=generated_at,
    )
    return PreparedImport(
        status=status,
        report=report,
        manifest=manifest,
        report_paths=report_paths,
        recipes=tuple(recipes),
        ingredient_lines=tuple(ingredient_lines),
        recipe_nutrition=tuple(nutrition_records),
        nutrient_mappings=tuple(mappings),
        input_hashes=input_hashes,
        row_counts=row_counts,
    )

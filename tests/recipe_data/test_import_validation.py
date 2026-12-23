from __future__ import annotations

import json
from pathlib import Path

import pytest

from fridge_to_fork.recipe_data.errors import SnapshotStorageError
from fridge_to_fork.recipe_data.importer import stage_import
from fridge_to_fork.recipe_data.importer.models import ImportRunStatus, Severity
from fridge_to_fork.recipe_data.snapshots import (
    get_active_snapshot,
    get_import_run,
    get_snapshot,
    load_snapshot_ingredient_lines,
    load_snapshot_recipes,
)


def finding_codes(result) -> set[str]:
    return {finding.code for finding in result.report.findings}


def test_missing_required_source_column_rejects_with_actionable_report(
    isolated_database_url: str, bundle_builder
) -> None:
    headers = [name for name in bundle_builder.source_headers if name != "Servings"]
    written = bundle_builder.write(source_headers=headers)

    result = stage_import(isolated_database_url, written.request)

    assert result.status is ImportRunStatus.REJECTED
    assert "missing_required_column" in finding_codes(result)
    assert any(
        "Servings" in finding.message or "Servings" in " ".join(finding.examples)
        for finding in result.report.findings
        if finding.code == "missing_required_column"
    )
    assert result.report_paths.json_report.is_file()
    assert result.report_paths.markdown_report.is_file()
    run = get_import_run(isolated_database_url, result.manifest.run_id)
    assert run is not None
    assert run.status is ImportRunStatus.REJECTED
    assert get_snapshot(isolated_database_url, "snap-001") is None


def test_missing_source_file_rejects_with_durable_report(
    isolated_database_url: str, bundle_builder
) -> None:
    written = bundle_builder.write()
    written.paths.source_recipes.unlink()

    result = stage_import(isolated_database_url, written.request)

    assert result.status is ImportRunStatus.REJECTED
    assert "missing_input_file" in finding_codes(result)
    assert result.report_paths.markdown_report.is_file()


def test_encoding_failure_rejects_with_actionable_report(
    isolated_database_url: str, bundle_builder
) -> None:
    written = bundle_builder.write(
        source_bytes=b"Srno,RecipeName\n\xff\xfe\n",
    )

    result = stage_import(isolated_database_url, written.request)

    assert result.status is ImportRunStatus.REJECTED
    assert "encoding_error" in finding_codes(result)
    assert result.report_paths.json_report.is_file()


def test_malformed_row_rejects_with_actionable_report(
    isolated_database_url: str, bundle_builder
) -> None:
    header = ",".join(bundle_builder.source_headers)
    written = bundle_builder.write(source_text=f"{header}\n1,only,two\n")

    result = stage_import(isolated_database_url, written.request)

    assert result.status is ImportRunStatus.REJECTED
    assert "malformed_row" in finding_codes(result)
    finding = next(f for f in result.report.findings if f.code == "malformed_row")
    assert finding.severity is Severity.ERROR
    assert finding.examples


@pytest.mark.parametrize(
    ("mutation", "expected_code"),
    [
        (lambda rows: rows[0].update(Srno=""), "missing_srno"),
        (lambda rows: rows[1].update(Srno="1"), "duplicate_srno"),
        (lambda rows: rows[0].update(Servings="0"), "invalid_servings"),
    ],
)
def test_invalid_source_identity_or_servings_rejects(
    isolated_database_url: str, bundle_builder, mutation, expected_code: str
) -> None:
    rows = bundle_builder.default_source_rows()
    mutation(rows)
    written = bundle_builder.write(source_rows=rows)

    result = stage_import(isolated_database_url, written.request)

    assert result.status is ImportRunStatus.REJECTED
    assert expected_code in finding_codes(result)
    assert get_active_snapshot(isolated_database_url) is None


def test_bundle_manifest_mismatches_reject_staging(
    isolated_database_url: str, bundle_builder
) -> None:
    written = bundle_builder.write()
    expected = bundle_builder.expectation(
        written,
        bundle_version="other-bundle",
        transform_version="other-transform",
        mapping_version="other-mapping",
        input_hashes={**written.hashes, "source_recipes": "0" * 64},
        row_counts={**written.row_counts, "source_recipes": 999},
    )
    request = written.request.model_copy(update={"expected": expected})

    result = stage_import(isolated_database_url, request)

    assert result.status is ImportRunStatus.REJECTED
    assert {
        "hash_mismatch",
        "row_count_mismatch",
        "bundle_version_mismatch",
        "transform_version_mismatch",
        "mapping_version_mismatch",
    } <= finding_codes(result)
    assert get_snapshot(isolated_database_url, "snap-001") is None


def test_calorie_cache_and_srno_coverage_mismatches_reject_staging(
    isolated_database_url: str, bundle_builder
) -> None:
    base = bundle_builder.write()
    cache = json.loads(base.paths.kcal_cache.read_text(encoding="utf-8"))
    cache["chicken"]["matched"] = "stale cache description"
    nutrition_rows = bundle_builder.default_nutrition_rows()
    calorie_rows = [
        {"Srno": row["Srno"], "RecipeName": row["RecipeName"],
         "calories_per_serving": row["calories_per_serving"]}
        for row in nutrition_rows
    ]
    calorie_rows[1]["calories_per_serving"] = "999.0"
    written = bundle_builder.write(
        nutrition_rows=nutrition_rows,
        calorie_rows=calorie_rows,
        nutrient_rows=bundle_builder.default_nutrient_rows(),
        cache=cache,
    )
    # Drop one eligible recipe from only the nutrient export to break coverage.
    written_path = written.paths.recipes_with_nutrients
    rows = written_path.read_text(encoding="utf-8").splitlines()
    written_path.write_text("\n".join(rows[:-1]) + "\n", encoding="utf-8")

    result = stage_import(isolated_database_url, written.request)

    assert result.status is ImportRunStatus.REJECTED
    assert "calorie_export_mismatch" in finding_codes(result)
    assert "cache_export_mismatch" in finding_codes(result)
    assert "derived_srno_coverage" in finding_codes(result)


def test_missing_translated_ingredients_are_retained_flagged_and_excluded(
    isolated_database_url: str, bundle_builder
) -> None:
    written = bundle_builder.write()

    result = stage_import(isolated_database_url, written.request)

    assert result.status is ImportRunStatus.VALIDATED
    report = result.report
    assert [item.source_srno for item in report.missing_translation_recipes] == ["3"]
    assert report.missing_translation_recipes[0].excluded_from_ingredient_matching
    assert report.summary.source_rows == 3
    assert report.summary.accepted_rows == 3
    assert report.summary.rejected_rows == 0
    assert report.summary.ingredient_matching_eligible_rows == 2
    assert report.summary.missing_translation_rows == 1

    recipes = load_snapshot_recipes(isolated_database_url, "snap-001")
    assert {recipe.source_srno for recipe in recipes} == {"1", "2", "3"}
    by_srno = {recipe.source_srno: recipe for recipe in recipes}
    assert by_srno["3"].ingredient_matching_eligible is False
    assert by_srno["3"].translation_status == "missing_translated_ingredients"
    lines = load_snapshot_ingredient_lines(isolated_database_url, "snap-001")
    assert {line.source_srno for line in lines} == {"1", "2"}
    assert all(line.recipe_id != "recipe-3" for line in lines)


def test_db_failure_during_import_leaves_prior_active_snapshot_unchanged(
    isolated_database_url: str, bundle_builder
) -> None:
    first = bundle_builder.write(snapshot_version="snap-first")
    first_result = stage_import(isolated_database_url, first.request)
    assert first_result.status is ImportRunStatus.VALIDATED
    from fridge_to_fork.recipe_data.snapshots import promote_snapshot

    promote_snapshot(isolated_database_url, "snap-first", approved_by="owner")
    second = bundle_builder.write(snapshot_version="snap-second")

    with pytest.raises(SnapshotStorageError):
        stage_import(
            "postgresql://user:secret@127.0.0.1:1/fridge_to_fork_test",
            second.request,
        )

    active = get_active_snapshot(isolated_database_url)
    assert active is not None
    assert active.snapshot_version == "snap-first"
    assert get_snapshot(isolated_database_url, "snap-second") is None

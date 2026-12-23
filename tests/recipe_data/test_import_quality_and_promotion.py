from __future__ import annotations

from pathlib import Path

import pytest

from fridge_to_fork.recipe_data.errors import SnapshotPromotionError
from fridge_to_fork.recipe_data.importer import stage_import
from fridge_to_fork.recipe_data.importer.models import (
    ImportRunStatus,
    SnapshotReviewStatus,
)
from fridge_to_fork.recipe_data.snapshots import (
    get_active_snapshot,
    get_import_run,
    get_snapshot,
    load_snapshot_ingredient_lines,
    load_snapshot_recipes,
    promote_snapshot,
)


def test_consistent_bundle_reports_quality_then_promotes_durably(
    isolated_database_url: str, bundle_builder
) -> None:
    source_rows = bundle_builder.default_source_rows()
    source_rows[1]["TranslatedRecipeName"] = "Tomato Soup"
    nutrition_rows = bundle_builder.default_nutrition_rows()
    nutrition_rows[0]["calories_per_serving"] = "20.0"
    nutrition_rows[1]["calories_per_serving"] = "2000.0"
    calorie_rows = [
        {"Srno": row["Srno"], "RecipeName": row["RecipeName"],
         "calories_per_serving": row["calories_per_serving"]}
        for row in nutrition_rows
    ]
    gram_rows = bundle_builder.default_gram_rows() + [
        {"Srno": "2", "line_no": "5", "raw": "200 liter Coconut milk",
         "name": "coconut milk", "synonyms": "", "qty": "200", "unit": "l",
         "grams": "200000.0", "status": "ok"},
    ]
    nutrient_rows = bundle_builder.default_nutrient_rows() + [
        {"name": "coconut milk",
         "matched": "Nuts, coconut milk, canned (liquid expressed from grated meat and water)",
         "fdc_id": "170173", "data_type": "SR Legacy", "score": "0.73",
         "query": "coconut milk", "kcal_per_100g": "230.0",
         "total_g": "200000.0"},
    ]
    written = bundle_builder.write(
        source_rows=source_rows,
        nutrition_rows=nutrition_rows,
        calorie_rows=calorie_rows,
        gram_rows=gram_rows,
        nutrient_rows=nutrient_rows,
    )
    inputs_before = {
        key: path.read_bytes()
        for key, path in {
            "source_recipes": written.paths.source_recipes,
            "recipes_with_nutrients": written.paths.recipes_with_nutrients,
            "recipes_with_calories": written.paths.recipes_with_calories,
            "ingredient_grams": written.paths.ingredient_grams,
            "ingredient_nutrients": written.paths.ingredient_nutrients,
            "kcal_cache": written.paths.kcal_cache,
        }.items()
    }

    result = stage_import(isolated_database_url, written.request)

    assert result.status is ImportRunStatus.VALIDATED
    report = result.report
    assert report.summary.source_rows == 3
    assert report.summary.accepted_rows == 3
    assert report.summary.rejected_rows == 0
    assert report.summary.ingredient_matching_eligible_rows == 2
    assert report.summary.missing_translation_rows == 1
    assert report.summary.duplicate_title_groups == 1
    assert report.summary.ingredient_line_count == 7
    assert report.duplicate_titles[0].title == "Tomato Soup"
    assert report.duplicate_titles[0].count == 2
    assert report.conversion_status_counts == {"ok": 6, "assumed": 1}
    assert [o.raw_text for o in report.unit_outliers] == [
        "200 liter Coconut milk"
    ]
    assert report.unit_outliers[0].grams == 200000.0
    nutrition = report.nutrition_completeness
    assert nutrition is not None
    assert nutrition.recipes == 2
    assert nutrition.very_low_calories == 1
    assert nutrition.very_high_calories == 1
    assert nutrition.macro_check_ok == 2
    assert nutrition.max_calories_per_serving == 2000.0

    mapping = report.mapping_review
    assert mapping is not None
    assert mapping.approved == 0
    assert mapping.total_mappings == 5
    assert mapping.pending_review == 3
    assert mapping.unmatched == 1
    assert mapping.rules == 1
    high_impact = {item.ingredient_name: item for item in mapping.high_impact}
    assert high_impact["coconut milk"].review_status == "pending_review"
    assert high_impact["chicken"].review_status == "pending_review"
    assert high_impact["mystery root"].review_status == "unmatched"
    assert high_impact["mystery root"].affected_recipe_count == 1
    assert high_impact["water"].review_status == "rule"

    markdown = result.report_paths.markdown_report.read_text(encoding="utf-8")
    assert "Quality Report" in markdown
    assert "200 liter Coconut milk" in markdown
    assert "mystery root" in markdown
    assert "Tomato Soup" in markdown
    assert "missing translated ingredients" in markdown.lower()

    manifest = result.manifest
    assert manifest.input_hashes == written.hashes
    assert manifest.transform_version == "transform-v1"
    assert manifest.mapping_version == "usda-map-v1"
    assert manifest.expected_rows == 3
    assert manifest.accepted_rows == 3
    assert manifest.rejected_rows == 0
    assert Path(manifest.report_path) == result.report_paths.json_report
    assert result.report_paths.manifest.is_file()
    assert json_loads(result.report_paths.json_report)["snapshot_version"] == "snap-001"

    # Import never auto-promotes; the active pointer changes only on explicit action.
    assert get_active_snapshot(isolated_database_url) is None
    staged = get_snapshot(isolated_database_url, "snap-001")
    assert staged is not None
    assert staged.review_status is SnapshotReviewStatus.PENDING_REVIEW
    assert staged.recipe_count == 3
    assert len(load_snapshot_recipes(isolated_database_url, "snap-001")) == 3
    assert len(
        load_snapshot_ingredient_lines(isolated_database_url, "snap-001")
    ) == 7

    promoted = promote_snapshot(
        isolated_database_url, "snap-001", approved_by="owner"
    )
    assert promoted.review_status is SnapshotReviewStatus.PROMOTED
    active = get_active_snapshot(isolated_database_url)
    assert active is not None
    assert active.snapshot_version == "snap-001"
    assert active.changed_by == "owner"
    run = get_import_run(isolated_database_url, result.manifest.run_id)
    assert run is not None
    assert run.status is ImportRunStatus.PROMOTED
    assert run.approved_by == "owner"

    for key, path in {
        "source_recipes": written.paths.source_recipes,
        "recipes_with_nutrients": written.paths.recipes_with_nutrients,
        "recipes_with_calories": written.paths.recipes_with_calories,
        "ingredient_grams": written.paths.ingredient_grams,
        "ingredient_nutrients": written.paths.ingredient_nutrients,
        "kcal_cache": written.paths.kcal_cache,
    }.items():
        assert path.read_bytes() == inputs_before[key]


def json_loads(path: Path) -> dict:
    import json

    return json.loads(path.read_text(encoding="utf-8"))


def test_rejected_import_cannot_be_promoted_and_prior_snapshot_stays_active(
    isolated_database_url: str, bundle_builder
) -> None:
    first = bundle_builder.write(snapshot_version="snap-good")
    first_result = stage_import(isolated_database_url, first.request)
    assert first_result.status is ImportRunStatus.VALIDATED
    promote_snapshot(isolated_database_url, "snap-good", approved_by="owner")

    bad_rows = bundle_builder.default_source_rows()
    bad_rows[0]["Servings"] = "0"
    second = bundle_builder.write(
        snapshot_version="snap-bad", source_rows=bad_rows
    )
    second_result = stage_import(isolated_database_url, second.request)
    assert second_result.status is ImportRunStatus.REJECTED
    assert get_snapshot(isolated_database_url, "snap-bad") is None

    with pytest.raises(SnapshotPromotionError):
        promote_snapshot(isolated_database_url, "snap-bad", approved_by="owner")

    active = get_active_snapshot(isolated_database_url)
    assert active is not None
    assert active.snapshot_version == "snap-good"


def test_restaging_same_version_and_inputs_is_idempotent(
    isolated_database_url: str, bundle_builder
) -> None:
    written = bundle_builder.write()

    first = stage_import(isolated_database_url, written.request)
    second = stage_import(isolated_database_url, written.request)

    assert first.status is ImportRunStatus.VALIDATED
    assert second.status is ImportRunStatus.VALIDATED
    assert second.manifest.run_id == first.manifest.run_id
    assert len(load_snapshot_recipes(isolated_database_url, "snap-001")) == 3
    assert get_active_snapshot(isolated_database_url) is None

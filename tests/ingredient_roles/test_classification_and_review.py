"""Tests for Feature 9 — Offline Essential/Optional Ingredient Classification."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from fridge_to_fork.ingredient_roles.classifier import (
    ClassifierProviderError,
    FakeRoleClassifier,
    LiveClassifierConfig,
    LiveClassifierConfigurationError,
    validate_live_classifier_config,
)
from fridge_to_fork.ingredient_roles.contracts import (
    APPROVED_THRESHOLD,
    MAX_MALFORMED_RETRIES,
    PENDING_THRESHOLD,
    ClassificationMethod,
    ClassifierInput,
    DraftIngredientLabel,
    ReviewDecision,
    ReviewDecisionAction,
    compute_role_cache_key,
)
from fridge_to_fork.ingredient_roles.validation import evaluate_classifier_output
from fridge_to_fork.ingredient_search.contracts import (
    IngredientRole,
    RoleReviewStatus,
)
from fridge_to_fork.recipe_data.errors import SnapshotStorageError
from fridge_to_fork.recipe_data.importer import stage_import
from fridge_to_fork.recipe_data.roles import (
    ClassificationRunRequest,
    RoleClassificationError,
    apply_role_review_decisions,
    dry_run_role_classification,
    load_recipe_roles,
    run_role_classification,
)


def _stage_sample_snapshot(
    bundle_builder,
    database_url: str,
    *,
    snapshot_version: str = "snap-roles-1",
    recipe_1_title: str = "Tomato Soup",
    recipe_1_second_ingredient: str = "onion",
) -> Path:
    source_rows = bundle_builder.default_source_rows()
    source_rows[0]["RecipeName"] = recipe_1_title
    source_rows[0]["TranslatedRecipeName"] = recipe_1_title
    gram_rows = bundle_builder.default_gram_rows()
    gram_rows[1]["name"] = recipe_1_second_ingredient
    nutrition_rows = bundle_builder.default_nutrition_rows()
    nutrition_rows[0]["RecipeName"] = recipe_1_title
    written = bundle_builder.write(
        snapshot_version=snapshot_version,
        source_rows=source_rows,
        gram_rows=gram_rows,
        nutrition_rows=nutrition_rows,
    )
    outcome = stage_import(database_url, written.request)
    assert outcome.status.value == "validated"
    return written.request.report_root


def test_missing_snapshot_aborts_before_any_classifier_call(
    isolated_database_url: str, tmp_path: Path
) -> None:
    classifier = FakeRoleClassifier()
    with pytest.raises(RoleClassificationError, match="snapshot"):
        run_role_classification(
            isolated_database_url,
            ClassificationRunRequest(
                snapshot_version="does-not-exist",
                classifier_version="gemini-prompt-v1",
                report_root=tmp_path / "reports",
            ),
            classifier,
        )
    assert classifier.call_count == 0


def test_database_unavailable_aborts_before_classifier_calls(tmp_path: Path) -> None:
    classifier = FakeRoleClassifier()
    bad_db = "postgresql://user:secret@127.0.0.1:1/fridge_to_fork_test"
    with pytest.raises(SnapshotStorageError):
        run_role_classification(
            bad_db,
            ClassificationRunRequest(
                snapshot_version="snap-1",
                classifier_version="gemini-prompt-v1",
                report_root=tmp_path / "reports",
            ),
            classifier,
        )
    assert classifier.call_count == 0


def test_structural_validation_rejects_malformed_outputs_and_routes_boundaries() -> None:
    assert APPROVED_THRESHOLD == 0.85
    assert PENDING_THRESHOLD == 0.60
    assert MAX_MALFORMED_RETRIES == 1

    recipe_input = ClassifierInput(
        source_srno="1",
        dish_name="Tomato Soup",
        canonical_ingredients=("tomato", "onion", "coriander"),
    )

    # Missing ingredient -> invalid
    missing_eval = evaluate_classifier_output(
        recipe_input,
        [
            {"canonical_name": "tomato", "role": "ESSENTIAL", "confidence": 0.95},
            {"canonical_name": "onion", "role": "ESSENTIAL", "confidence": 0.90},
        ],
    )
    assert not missing_eval.structurally_valid

    # Duplicate / extra ingredient -> invalid
    extra_eval = evaluate_classifier_output(
        recipe_input,
        [
            {"canonical_name": "tomato", "role": "ESSENTIAL", "confidence": 0.95},
            {"canonical_name": "onion", "role": "ESSENTIAL", "confidence": 0.90},
            {"canonical_name": "coriander", "role": "OPTIONAL", "confidence": 0.88},
            {"canonical_name": "garlic", "role": "OPTIONAL", "confidence": 0.88},
        ],
    )
    assert not extra_eval.structurally_valid

    # Out-of-range confidence or invalid role -> invalid
    bad_conf = evaluate_classifier_output(
        recipe_input,
        [
            {"canonical_name": "tomato", "role": "ESSENTIAL", "confidence": 1.2},
            {"canonical_name": "onion", "role": "ESSENTIAL", "confidence": 0.90},
            {"canonical_name": "coriander", "role": "OPTIONAL", "confidence": 0.88},
        ],
    )
    assert not bad_conf.structurally_valid

    # Exact F9-D04 boundary routing: 0.85 approved, 0.84 pending, 0.60 pending, 0.59 rejected
    boundary_input = ClassifierInput(
        source_srno="10",
        dish_name="Boundary Curry",
        canonical_ingredients=("a", "b", "c", "d"),
    )
    routed = evaluate_classifier_output(
        boundary_input,
        [
            {"canonical_name": "a", "role": "ESSENTIAL", "confidence": 0.85},
            {"canonical_name": "b", "role": "ESSENTIAL", "confidence": 0.84},
            {"canonical_name": "c", "role": "OPTIONAL", "confidence": 0.60},
            {"canonical_name": "d", "role": "OPTIONAL", "confidence": 0.59},
        ],
    )
    assert routed.structurally_valid
    by_name = {item.canonical_name: item.review_status for item in routed.labels}
    assert by_name == {
        "a": RoleReviewStatus.APPROVED,
        "b": RoleReviewStatus.PENDING_REVIEW,
        "c": RoleReviewStatus.PENDING_REVIEW,
        "d": RoleReviewStatus.REJECTED,
    }


def test_malformed_output_retries_once_then_lands_in_review_queue_never_approved(
    bundle_builder, isolated_database_url: str
) -> None:
    report_root = _stage_sample_snapshot(bundle_builder, isolated_database_url)
    classifier = FakeRoleClassifier(
        scripted_raw_responses={
            "1": [
                [{"canonical_name": "tomato", "role": "ESSENTIAL", "confidence": 0.95}],
                [{"canonical_name": "tomato", "role": "ESSENTIAL", "confidence": 0.95}],
            ]
        }
    )
    summary = run_role_classification(
        isolated_database_url,
        ClassificationRunRequest(
            snapshot_version="snap-roles-1",
            classifier_version="gemini-prompt-v1",
            report_root=report_root,
        ),
        classifier,
    )
    # Recipe 1 attempted once + 1 retry = 2 calls, plus recipe 2 = 1 call -> 3 calls total
    # (Recipe 3 has blank TranslatedIngredients and is ineligible / has 0 lines)
    assert classifier.call_count == 3
    recipe_1_roles = load_recipe_roles(isolated_database_url, "snap-roles-1", "1")
    assert len(recipe_1_roles) == 2
    assert all(r.review_status is RoleReviewStatus.REJECTED for r in recipe_1_roles)
    assert summary.rejected_label_count == 2


def test_mid_run_provider_outage_persists_completed_recipes_and_resumes_idempotently(
    bundle_builder, isolated_database_url: str
) -> None:
    report_root = _stage_sample_snapshot(bundle_builder, isolated_database_url)
    outage_classifier = FakeRoleClassifier(fail_on_srnos={"2"})

    partial = run_role_classification(
        isolated_database_url,
        ClassificationRunRequest(
            snapshot_version="snap-roles-1",
            classifier_version="gemini-prompt-v1",
            report_root=report_root,
        ),
        outage_classifier,
    )
    assert partial.completed_recipes == 1
    assert partial.incomplete_recipes == 1
    assert len(load_recipe_roles(isolated_database_url, "snap-roles-1", "1")) == 2
    assert load_recipe_roles(isolated_database_url, "snap-roles-1", "2") == ()

    # Resume with healthy classifier: only recipe 2 is called!
    healthy_classifier = FakeRoleClassifier()
    dry_run = dry_run_role_classification(
        isolated_database_url,
        ClassificationRunRequest(
            snapshot_version="snap-roles-1",
            classifier_version="gemini-prompt-v1",
            report_root=report_root,
        ),
    )
    assert dry_run.expected_provider_calls == 1

    resumed = run_role_classification(
        isolated_database_url,
        ClassificationRunRequest(
            snapshot_version="snap-roles-1",
            classifier_version="gemini-prompt-v1",
            report_root=report_root,
        ),
        healthy_classifier,
    )
    assert healthy_classifier.call_count == 1
    assert resumed.completed_recipes == 2
    assert resumed.incomplete_recipes == 0

    # Re-running completed snapshot makes zero classifier calls
    rerun_classifier = FakeRoleClassifier()
    run_role_classification(
        isolated_database_url,
        ClassificationRunRequest(
            snapshot_version="snap-roles-1",
            classifier_version="gemini-prompt-v1",
            report_root=report_root,
        ),
        rerun_classifier,
    )
    assert rerun_classifier.call_count == 0


def test_operator_review_decisions_finalize_pending_labels_and_reject_non_recipe_items(
    bundle_builder, isolated_database_url: str
) -> None:
    report_root = _stage_sample_snapshot(bundle_builder, isolated_database_url)
    classifier = FakeRoleClassifier(
        custom_outputs={
            "1": (
                DraftIngredientLabel(
                    canonical_name="tomato",
                    role=IngredientRole.ESSENTIAL,
                    confidence=0.92,
                ),
                DraftIngredientLabel(
                    canonical_name="onion",
                    role=IngredientRole.OPTIONAL,
                    confidence=0.72,
                ),
            )
        }
    )
    initial = run_role_classification(
        isolated_database_url,
        ClassificationRunRequest(
            snapshot_version="snap-roles-1",
            classifier_version="gemini-prompt-v1",
            report_root=report_root,
        ),
        classifier,
    )
    assert initial.pending_label_count == 1
    report_json = json.loads(
        (report_root / "snap-roles-1" / "role-classification-report.json").read_text(
            encoding="utf-8"
        )
    )
    assert any(
        item["source_srno"] == "1" and item["canonical_name"] == "onion"
        for item in report_json["review_queue"]
    )

    # Non-recipe ingredient cannot be approved
    with pytest.raises(RoleClassificationError, match="not a pending"):
        apply_role_review_decisions(
            isolated_database_url,
            snapshot_version="snap-roles-1",
            decisions=(
                ReviewDecision(
                    source_srno="1",
                    canonical_name="truffle oil",
                    action=ReviewDecisionAction.APPROVE,
                    role=IngredientRole.OPTIONAL,
                    reviewer="operator@demo",
                ),
            ),
            report_root=report_root,
        )

    # Approve the pending onion role
    updated = apply_role_review_decisions(
        isolated_database_url,
        snapshot_version="snap-roles-1",
        decisions=(
            ReviewDecision(
                source_srno="1",
                canonical_name="onion",
                action=ReviewDecisionAction.APPROVE,
                role=IngredientRole.ESSENTIAL,
                reviewer="operator@demo",
            ),
        ),
        report_root=report_root,
    )
    assert updated.pending_label_count == 0
    roles = {
        item.canonical_name: item
        for item in load_recipe_roles(isolated_database_url, "snap-roles-1", "1")
    }
    assert roles["onion"].review_status is RoleReviewStatus.APPROVED
    assert roles["onion"].role is IngredientRole.ESSENTIAL
    assert roles["onion"].method is ClassificationMethod.MANUAL_REVIEW
    assert classifier.call_count == 2  # load_recipe_roles made zero calls!


def test_cross_snapshot_cache_reuses_unchanged_recipes_and_reclassifies_changed_ones(
    bundle_builder, isolated_database_url: str
) -> None:
    report_root = _stage_sample_snapshot(
        bundle_builder, isolated_database_url, snapshot_version="snap-v1"
    )
    first_classifier = FakeRoleClassifier()
    first_summary = run_role_classification(
        isolated_database_url,
        ClassificationRunRequest(
            snapshot_version="snap-v1",
            classifier_version="gemini-prompt-v1",
            report_root=report_root,
        ),
        first_classifier,
    )
    assert first_classifier.call_count == 2

    # Stage snap-v2 where Recipe 1 changed ingredient ("garlic" instead of "onion") and Recipe 2 is identical
    _stage_sample_snapshot(
        bundle_builder,
        isolated_database_url,
        snapshot_version="snap-v2",
        recipe_1_second_ingredient="garlic",
    )
    second_classifier = FakeRoleClassifier()
    dry = dry_run_role_classification(
        isolated_database_url,
        ClassificationRunRequest(
            snapshot_version="snap-v2",
            classifier_version="gemini-prompt-v1",
            report_root=report_root,
        ),
    )
    assert dry.cache_hit_recipes == 1
    assert dry.expected_provider_calls == 1

    second_summary = run_role_classification(
        isolated_database_url,
        ClassificationRunRequest(
            snapshot_version="snap-v2",
            classifier_version="gemini-prompt-v1",
            report_root=report_root,
        ),
        second_classifier,
    )
    assert second_classifier.call_count == 1
    assert second_summary.cache_hit_recipes == 1
    reused_roles = load_recipe_roles(isolated_database_url, "snap-v2", "2")
    assert len(reused_roles) == 4
    assert all(r.source_run_id == first_summary.run_id for r in reused_roles)

    # Bumping classifier_version changes cache key
    assert compute_role_cache_key(
        "gemini-prompt-v1", "Chicken Rice", ("rice", "chicken")
    ) != compute_role_cache_key(
        "gemini-prompt-v2", "Chicken Rice", ("rice", "chicken")
    )


def test_live_classifier_config_rejects_bad_values_without_leaking_secrets() -> None:
    secret_value = "SUPER_SECRET_CLASSIFIER_KEY_999"
    with pytest.raises(LiveClassifierConfigurationError) as exc_info:
        validate_live_classifier_config(
            LiveClassifierConfig(
                api_key=secret_value,
                model_name="",
                prompt_version="v1",
                endpoint_url="http://insecure.example.com/v1",
            )
        )
    assert secret_value not in str(exc_info.value)

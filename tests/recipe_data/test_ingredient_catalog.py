"""Tests for Feature 8 Slice 4 — Feature 4 Catalogue Provider & Cuisine Options."""

from __future__ import annotations

import pytest

from fridge_to_fork.ingredient_roles.classifier import FakeRoleClassifier
from fridge_to_fork.ingredient_roles.contracts import DraftIngredientLabel
from fridge_to_fork.ingredient_search.catalog import IngredientCatalog
from fridge_to_fork.ingredient_search.contracts import (
    CatalogReason,
    CatalogStatus,
    DietPreference,
    IngredientCatalogQuery,
    IngredientRole,
    PreferenceCriteria,
    PreferenceKey,
    PreferenceMatch,
    PreferenceValueStatus,
)
from fridge_to_fork.ingredient_search.outcomes import (
    IngredientSearchAction,
    resolve_ingredient_search,
)
from fridge_to_fork.recipe_data.importer import stage_import
from fridge_to_fork.recipe_data.ingredient_catalog import (
    SnapshotIngredientCatalogProvider,
    approve_ingredient_mapping,
    list_eligible_cuisines,
)
from fridge_to_fork.recipe_data.roles import (
    ClassificationRunRequest,
    run_role_classification,
)
from fridge_to_fork.recipe_data.snapshots.promotion import promote_snapshot


def _prepare_promoted_snapshot(
    bundle_builder,
    database_url: str,
    *,
    snapshot_version: str = "snap-cat-1",
    classify_roles: bool = True,
    pending_onion: bool = False,
) -> None:
    source_rows = bundle_builder.default_source_rows()
    source_rows[0]["Cuisine"] = "Indian"
    source_rows[0]["Diet"] = "Vegetarian"
    source_rows[1]["Cuisine"] = "Thai"
    source_rows[1]["Diet"] = "Non Vegeterian"
    gram_rows = bundle_builder.default_gram_rows()
    gram_rows[0]["synonyms"] = "roma tomato;plum tomato"
    written = bundle_builder.write(
        snapshot_version=snapshot_version,
        source_rows=source_rows,
        gram_rows=gram_rows,
    )
    res = stage_import(database_url, written.request)
    assert res.status.value == "validated"
    if classify_roles:
        custom = {}
        if pending_onion:
            custom["1"] = (
                DraftIngredientLabel(
                    canonical_name="tomato",
                    role=IngredientRole.ESSENTIAL,
                    confidence=0.92,
                ),
                DraftIngredientLabel(
                    canonical_name="onion",
                    role=IngredientRole.ESSENTIAL,
                    confidence=0.70,
                ),
            )
        run_role_classification(
            database_url,
            ClassificationRunRequest(
                snapshot_version=snapshot_version,
                classifier_version="cls-v1",
                report_root=written.request.report_root,
            ),
            FakeRoleClassifier(custom_outputs=custom),
        )
    promote_snapshot(database_url, snapshot_version, approved_by="owner@demo")


def test_database_unavailable_returns_unavailable_not_no_match() -> None:
    provider = SnapshotIngredientCatalogProvider(
        "postgresql://user:secret@127.0.0.1:1/fridge_to_fork_test"
    )
    catalog = IngredientCatalog(provider)
    response = catalog.search(
        IngredientCatalogQuery(
            ingredient_names=("tomato",),
            preference_revision=0,
            search_generation="gen-1",
        )
    )
    assert response.status is CatalogStatus.UNAVAILABLE
    assert response.reason is CatalogReason.CATALOGUE_UNAVAILABLE


def test_stale_cuisine_snapshot_and_low_count_cuisine_cutoff(
    bundle_builder, isolated_database_url: str
) -> None:
    _prepare_promoted_snapshot(bundle_builder, isolated_database_url)
    options_all = list_eligible_cuisines(isolated_database_url, min_recipe_count=1)
    assert options_all.snapshot_version == "snap-cat-1"
    assert {c.cuisine_id for c in options_all.cuisines} == {"Indian", "Thai"}

    options_high_cutoff = list_eligible_cuisines(
        isolated_database_url, min_recipe_count=3
    )
    assert options_high_cutoff.cuisines == ()

    provider = SnapshotIngredientCatalogProvider(isolated_database_url)
    stale = provider.query_ingredient_candidates(
        IngredientCatalogQuery(
            ingredient_names=("tomato",),
            cuisine_id="Indian",
            cuisine_snapshot_version="old-snap-000",
            preference_revision=0,
            search_generation="gen-1",
        )
    )
    assert stale.status is CatalogStatus.STALE
    assert stale.reason in {CatalogReason.STALE_CUISINE, CatalogReason.STALE_SNAPSHOT}


def test_recognized_vs_unrecognized_and_unapproved_roles_stay_uncertain(
    bundle_builder, isolated_database_url: str
) -> None:
    _prepare_promoted_snapshot(
        bundle_builder, isolated_database_url, pending_onion=True
    )
    provider = SnapshotIngredientCatalogProvider(isolated_database_url)
    response = provider.query_ingredient_candidates(
        IngredientCatalogQuery(
            ingredient_names=("roma tomato", "dragonfruit"),
            preference_revision=1,
            search_generation="gen-2",
        )
    )
    assert response.status is CatalogStatus.SUCCESS
    assert [r.canonical_name for r in response.recognized_ingredients] == ["tomato"]
    assert response.unrecognized_ingredients == ("dragonfruit",)

    outcome = resolve_ingredient_search(response)
    # Recipe 1 has pending_review onion, so it cannot be a confirmed RELIABLE match!
    assert outcome.action is IngredientSearchAction.SHOW_OTHER_POSSIBILITIES


def test_strict_preferences_and_cuisine_no_match_stay_distinct(
    bundle_builder, isolated_database_url: str
) -> None:
    _prepare_promoted_snapshot(bundle_builder, isolated_database_url)
    provider = SnapshotIngredientCatalogProvider(isolated_database_url)

    # Unsupported cuisine -> CUISINE_NO_MATCH
    cuisine_miss = provider.query_ingredient_candidates(
        IngredientCatalogQuery(
            ingredient_names=("tomato", "onion"),
            cuisine_id="Mexican",
            cuisine_snapshot_version="snap-cat-1",
            preference_revision=0,
            search_generation="gen-3",
        )
    )
    assert cuisine_miss.status is CatalogStatus.NO_MATCH
    assert cuisine_miss.reason is CatalogReason.CUISINE_NO_MATCH

    # Estimated calories NEVER satisfy strict max_calories_per_serving (F3-D23)
    calorie_miss = provider.query_ingredient_candidates(
        IngredientCatalogQuery(
            ingredient_names=("tomato", "onion"),
            preferences=PreferenceCriteria(max_calories_per_serving=500),
            preference_revision=1,
            search_generation="gen-4",
        )
    )
    assert calorie_miss.status is CatalogStatus.NO_MATCH
    assert calorie_miss.reason is CatalogReason.PREFERENCE_NO_MATCH

    # Approve tomato & onion mappings -> Recipe 1 calories become KNOWN and pass strict limit!
    approve_ingredient_mapping(
        isolated_database_url,
        snapshot_version="snap-cat-1",
        canonical_name="tomato",
        reviewer="owner@demo",
    )
    approve_ingredient_mapping(
        isolated_database_url,
        snapshot_version="snap-cat-1",
        canonical_name="onion",
        fdc_id="170000",
        matched_description="Onions, raw",
        nutrients_per_100g={"kcal_per_100g": 40.0, "protein_g_per_100g": 1.1},
        reviewer="owner@demo",
    )
    strict_hit = provider.query_ingredient_candidates(
        IngredientCatalogQuery(
            ingredient_names=("tomato", "onion"),
            preferences=PreferenceCriteria(
                diet=DietPreference.VEGETARIAN,
                max_calories_per_serving=300,
            ),
            preference_revision=2,
            search_generation="gen-5",
        )
    )
    assert strict_hit.status is CatalogStatus.SUCCESS
    assert [c.source_srno for c in strict_hit.candidates] == ["1"]
    ev_by_key = {e.preference: e for e in strict_hit.candidates[0].preference_evidence}
    assert ev_by_key[PreferenceKey.DIET].match is PreferenceMatch.MATCH
    assert (
        ev_by_key[PreferenceKey.MAX_CALORIES_PER_SERVING].value_status
        is PreferenceValueStatus.KNOWN
    )
    assert (
        ev_by_key[PreferenceKey.MAX_CALORIES_PER_SERVING].match
        is PreferenceMatch.MATCH
    )

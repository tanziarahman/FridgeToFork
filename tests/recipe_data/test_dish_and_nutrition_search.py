"""Tests for Feature 8 Slices 3 & 5 — Local Dish Search, Detail Read, Substitutions & Nutrition."""

from __future__ import annotations

from fridge_to_fork.ingredient_roles.classifier import FakeRoleClassifier
from fridge_to_fork.ingredient_search.contracts import (
    DietPreference,
    NutritionGoal,
    PreferenceCriteria,
    PreferenceValueStatus,
)
from fridge_to_fork.recipe_data.detail_read import get_local_recipe_detail
from fridge_to_fork.recipe_data.dish_search import (
    DishMatchTier,
    DishSearchStatus,
    find_similar_local_dishes,
    search_local_dishes,
)
from fridge_to_fork.recipe_data.importer import stage_import
from fridge_to_fork.recipe_data.ingredient_catalog import approve_ingredient_mapping
from fridge_to_fork.recipe_data.nutrition import (
    NutritionParseStatus,
    evaluate_explicit_nutrition_search,
    parse_nutrition_request,
)
from fridge_to_fork.recipe_data.roles import (
    ClassificationRunRequest,
    run_role_classification,
)
from fridge_to_fork.recipe_data.snapshots.promotion import promote_snapshot
from fridge_to_fork.recipe_data.substitutions import suggest_ingredient_substitute


def _setup_dish_catalogue(bundle_builder, database_url: str) -> None:
    source_rows = bundle_builder.default_source_rows()
    # Add a duplicate-title dish to verify stable Srno distinction
    dup = dict(source_rows[0])
    dup["Srno"] = "4"
    dup["URL"] = "https://example.test/tomato-soup-homestyle"
    dup["PrepTimeInMins"] = ""  # missing prep time must show None/Unavailable, never 0
    source_rows.append(dup)

    nutrition_rows = bundle_builder.default_nutrition_rows()
    nutrition_rows.append(
        {
            "Srno": "4",
            "RecipeName": "Tomato Soup",
            "calories_per_serving": "",
            "calories_complete": "False",
            "macro_check": "missing",
        }
    )
    gram_rows = bundle_builder.default_gram_rows()
    gram_rows.append(
        {
            "Srno": "4",
            "line_no": "1",
            "raw": "2 Tomatoes",
            "name": "tomato",
            "synonyms": "",
            "qty": "2",
            "unit": "piece",
            "grams": "200.0",
            "status": "ok",
        }
    )

    written = bundle_builder.write(
        snapshot_version="snap-dish-1",
        source_rows=source_rows,
        nutrition_rows=nutrition_rows,
        gram_rows=gram_rows,
    )
    res = stage_import(database_url, written.request)
    assert res.status.value == "validated"
    run_role_classification(
        database_url,
        ClassificationRunRequest(
            snapshot_version="snap-dish-1",
            classifier_version="cls-v1",
            report_root=written.request.report_root,
        ),
        FakeRoleClassifier(),
    )
    promote_snapshot(database_url, "snap-dish-1", approved_by="owner@demo")


def test_dish_search_rejects_empty_and_handles_unavailable_db() -> None:
    empty = search_local_dishes("postgresql://u:p@127.0.0.1:1/fridge_to_fork_test", "   ")
    assert empty.status is DishSearchStatus.VALIDATION_ERROR

    unavail = search_local_dishes(
        "postgresql://u:p@127.0.0.1:1/fridge_to_fork_test", "Tomato Soup"
    )
    assert unavail.status is DishSearchStatus.UNAVAILABLE


def test_dish_search_distinguishes_duplicate_titles_and_preference_only_miss(
    bundle_builder, isolated_database_url: str
) -> None:
    _setup_dish_catalogue(bundle_builder, isolated_database_url)

    hit = search_local_dishes(isolated_database_url, "Tomato Soup")
    assert hit.status is DishSearchStatus.SUCCESS
    assert hit.match_tier is DishMatchTier.PLAUSIBLE
    assert [c.source_srno for c in hit.candidates] == ["1", "4"]

    # Preference-only miss: Tomato Soup exists locally (Vegetarian), user asks Non-Vegetarian.
    # Must report PREFERENCE_NO_MATCH while recording had_plausible_local_dish=True so web fallback never fires!
    pref_miss = search_local_dishes(
        isolated_database_url,
        "Tomato Soup",
        preferences=PreferenceCriteria(diet=DietPreference.NON_VEGETARIAN),
    )
    assert pref_miss.status is DishSearchStatus.PREFERENCE_NO_MATCH
    assert pref_miss.had_plausible_local_dish is True

    # Genuine local miss: dish does not exist locally
    miss = search_local_dishes(isolated_database_url, "Pad See Ew")
    assert miss.status is DishSearchStatus.NO_PLAUSIBLE_LOCAL_MATCH
    assert miss.had_plausible_local_dish is False

    # Similar dishes only ever return actual snapshot records
    similar = find_similar_local_dishes(isolated_database_url, "Tomato Rasam")
    assert all(item.source_srno in {"1", "2", "3", "4"} for item in similar)
    assert any(item.source_srno == "1" for item in similar)


def test_local_recipe_detail_never_turns_unavailable_into_zero_and_substitutions_work(
    bundle_builder, isolated_database_url: str
) -> None:
    _setup_dish_catalogue(bundle_builder, isolated_database_url)

    detail_4 = get_local_recipe_detail(
        isolated_database_url, snapshot_version="snap-dish-1", source_srno="4"
    )
    assert detail_4 is not None
    assert detail_4.prep_time_mins is None
    assert detail_4.nutrition.calories.status is PreferenceValueStatus.UNAVAILABLE
    assert detail_4.nutrition.calories.value is None  # NEVER 0!

    sub_known = suggest_ingredient_substitute("heavy cream")
    assert len(sub_known) >= 1
    sub_none = suggest_ingredient_substitute("unobtainium berry")
    assert sub_none == ()


def test_nutrition_parser_clarifies_ambiguous_and_enforces_hard_quality_gate(
    bundle_builder, isolated_database_url: str
) -> None:
    _setup_dish_catalogue(bundle_builder, isolated_database_url)

    ambiguous = parse_nutrition_request("something around 400 calories")
    assert ambiguous.status is NutritionParseStatus.AMBIGUOUS

    explicit = parse_nutrition_request("under 200 calories and high protein")
    assert explicit.status is NutritionParseStatus.PARSED
    assert explicit.max_calories == 200.0
    assert explicit.goal is NutritionGoal.HIGH_PROTEIN

    # Before mapping approval, calories_complete=True alone is NOT enough for a hard match!
    unapproved_eval = evaluate_explicit_nutrition_search(
        isolated_database_url, explicit
    )
    assert unapproved_eval.hard_matches == ()
    assert len(unapproved_eval.near_misses) >= 1
    assert "unverified" in unapproved_eval.near_misses[0].failed_conditions[0].lower()

    # Approve tomato & onion mappings -> Recipe 1 passes strict quality gate (<200 kcal/serving)!
    approve_ingredient_mapping(
        isolated_database_url,
        snapshot_version="snap-dish-1",
        canonical_name="tomato",
        nutrients_per_100g={
            "kcal_per_100g": 18.0,
            "protein_g_per_100g": 0.9,
            "carbs_g_per_100g": 3.9,
            "fat_g_per_100g": 0.2,
        },
        reviewer="owner@demo",
    )
    approve_ingredient_mapping(
        isolated_database_url,
        snapshot_version="snap-dish-1",
        canonical_name="onion",
        fdc_id="170000",
        matched_description="Onions, raw",
        nutrients_per_100g={
            "kcal_per_100g": 40.0,
            "protein_g_per_100g": 1.1,
            "carbs_g_per_100g": 9.3,
            "fat_g_per_100g": 0.1,
        },
        reviewer="owner@demo",
    )
    approved_eval = evaluate_explicit_nutrition_search(isolated_database_url, explicit)
    assert [m.source_srno for m in approved_eval.hard_matches] == ["1"]

    # Tight limit (under 20 kcal) produces a near-miss stating the violated condition
    tight = parse_nutrition_request("under 20 calories")
    tight_eval = evaluate_explicit_nutrition_search(isolated_database_url, tight)
    assert tight_eval.hard_matches == ()
    assert tight_eval.near_misses[0].source_srno == "1"
    assert "20" in tight_eval.near_misses[0].failed_conditions[0]

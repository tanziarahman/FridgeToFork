"""Error-first tests for Feature 6 grouped results, calories labels, and see-more."""

from __future__ import annotations

import pytest

from fridge_to_fork.accounts import AccountService, FakeIdentityProvider
from fridge_to_fork.conversations import ConversationService
from fridge_to_fork.ingredient_search.contracts import (
    PreferenceEvidence,
    PreferenceKey,
    PreferenceMatch,
    PreferenceValueStatus,
)
from fridge_to_fork.recipe_data.dish_search import (
    DishMatchTier,
    DishSearchStatus,
    LocalDishCandidate,
    LocalDishSearchResponse,
)
from fridge_to_fork.recipe_data.nutrition import (
    NutrientValue,
    RecipeNutritionProfile,
)
from fridge_to_fork.recipe_data.web_recipes import ValidatedWebRecipe
from fridge_to_fork.search_results import (
    CardSource,
    ResultCard,
    ResultCursorError,
    ResultNotFoundError,
    ResultStreamState,
    ResultSurfaceStatus,
    ResultsService,
    calories_display,
    safe_validate_card,
)
from fridge_to_fork.search_start import (
    RecipeNameSearchStartRequest,
    SearchApplication,
    SearchExecutionResult,
    SearchExecutionStatus,
    TerminalSearchStatus,
    WebCandidateResult,
)


def _nutrition(*, calories: float | None, status: PreferenceValueStatus) -> RecipeNutritionProfile:
    cal = NutrientValue(value=calories, unit="kcal", status=status, provenance="test")
    other = NutrientValue(
        value=None, unit="g", status=PreferenceValueStatus.UNAVAILABLE, provenance="test"
    )
    return RecipeNutritionProfile(
        calories=cal,
        protein_g=other,
        carbs_g=other,
        fat_g=other,
        hard_match_eligible=False,
    )


def _dish(srno: str, name: str, *, score: float = 0.95, tier=DishMatchTier.PLAUSIBLE, nutrition=None) -> LocalDishCandidate:
    return LocalDishCandidate(
        recipe_id=f"recipe-{srno}",
        source_srno=srno,
        recipe_name=name,
        cuisine="Indian",
        diet_raw="Vegetarian",
        prep_time_mins=5,
        cook_time_mins=10,
        total_time_mins=15,
        servings=2,
        snapshot_version="snap-1",
        match_score=score,
        match_tier=tier,
        nutrition=nutrition or _nutrition(calories=120.0, status=PreferenceValueStatus.KNOWN),
    )


def test_card_validation_rejects_bad_web_and_labels_missing_or_estimated_calories():
    unavailable = calories_display(None)
    assert unavailable.value is None
    assert "unavailable" in unavailable.label.lower()
    assert unavailable.status is PreferenceValueStatus.UNAVAILABLE

    estimated = calories_display(
        _nutrition(calories=240.0, status=PreferenceValueStatus.ESTIMATED)
    )
    assert "estimated" in estimated.label.lower()
    assert estimated.value == 240.0

    valid_local = ResultCard(
        candidate_id="local:snap:1",
        source=CardSource.LOCAL,
        source_tag="Local",
        display_group="RELIABLE",
        rank=1,
        title="Tomato Soup",
        calories=unavailable,
    )
    assert safe_validate_card(valid_local.model_dump()) is not None
    invalid_web_payload = {
        **valid_local.model_dump(),
        "candidate_id": "web:1",
        "source": "web",
        "source_tag": "From the web",
        "source_url": "http://unsafe.example/recipe",
        "web_cache_key": "cache-1",
    }
    assert safe_validate_card(invalid_web_payload) is None
    untagged_web = {
        **invalid_web_payload,
        "source_url": "https://recipes.example/recipe",
        "source_tag": "Local",
    }
    assert safe_validate_card(untagged_web) is None
    missing_ref = {
        **invalid_web_payload,
        "source_url": "https://recipes.example/recipe",
        "web_cache_key": None,
    }
    assert safe_validate_card(missing_ref) is None


def test_stream_initial_limit_order_dedupe_and_continuation_cap():
    def card(rank: int, ident: str, group: str = "RELIABLE") -> ResultCard:
        return ResultCard(
            candidate_id=ident,
            source=CardSource.LOCAL,
            source_tag="Local",
            display_group=group,
            rank=rank,
            title=f"Dish {ident}",
            calories=calories_display(None),
        )

    reliable = [card(i, f"local:snap:{i}") for i in range(1, 6)]
    # duplicate candidate id and out-of-order input
    reliable.append(card(2, "local:snap:2"))
    other = [card(100, f"local:snap:o{i}", "OTHER_POSSIBILITIES") for i in range(1, 3)]
    state = ResultStreamState.build("query-1", 3, reversed(reliable), other)
    assert [c.candidate_id for c in state.reliable] == [f"local:snap:{i}" for i in range(1, 6)]
    assert state.visible_reliable == 3
    assert state.visible_other == 2  # other not counted toward reliable cap
    assert state.continuation_cursor() is not None

    cursor = state.continuation_cursor()
    updated, appended, new_other = state.next_page(cursor)
    assert [c.candidate_id for c in appended] == ["local:snap:4", "local:snap:5"]
    assert updated.visible_reliable == 5
    assert updated.continuation_cursor() is None
    # repeated cursor is detected
    with pytest.raises(ResultCursorError):
        updated.next_page(cursor)
    with pytest.raises(ResultCursorError):
        state.next_page("garbage")
    with pytest.raises(ResultCursorError):
        state.next_page("v1:other-query:3:3:2")
    with pytest.raises(ResultCursorError):
        state.next_page(cursor, active_generation=4)
    # fewer than three reliable cards render fewer, never padded by other
    small = ResultStreamState.build("q2", 1, reliable[:2], other)
    assert small.visible_reliable == 2
    assert small.visible_other == 2
    local, others = small.initial_slices()
    assert len(local) == 2
    assert all(c.display_group == "OTHER_POSSIBILITIES" for c in others)


def test_results_service_groups_local_and_web_and_marks_unverified_web_separately():
    web_recipe = ValidatedWebRecipe(
        web_recipe_id="webcache-1",
        title="Web Pad Thai",
        source_url="https://recipes.example/pad-thai",
        ingredients=("200 g rice noodles", "2 tbsp sauce"),
        steps=("Cook noodles.", "Toss with sauce."),
        nutrition=_nutrition(calories=None, status=PreferenceValueStatus.UNAVAILABLE),
        permission_basis="fixture",
    )
    dish_response = LocalDishSearchResponse(
        status=DishSearchStatus.SUCCESS,
        match_tier=DishMatchTier.PLAUSIBLE,
        snapshot_version="snap-1",
        had_plausible_local_dish=True,
        candidates=(_dish("1", "Local Pad Thai"),),
        near_misses=(_dish("9", "Similar Noodles", score=0.5, tier=DishMatchTier.WEAK),),
    )
    result = SearchExecutionResult(
        status=SearchExecutionStatus.COMPLETED,
        terminal_status=TerminalSearchStatus.SUCCESS,
        path="recipe_name",
        query_id="q-web",
        conversation_id="c1",
        account_id="a1",
        generation=1,
        snapshot_version="snap-1",
        dish_response=dish_response,
        web_candidates=(
            WebCandidateResult(
                recipe=web_recipe,
                cache_key="webcache-1",
                unverified=True,
                preference_failure_reason="unverified web data",
            ),
            WebCandidateResult(
                recipe=web_recipe.model_copy(
                    update={
                        "web_recipe_id": "bad-web",
                        "source_url": "http://insecure.example/x",
                    }
                ),
                transient_ref="transient-1",
            ),
        ),
    )
    service = ResultsService("unused")
    reliable, other = service.build_cards(result)
    assert [card.title for card in reliable] == ["Local Pad Thai"]
    assert all(card.source is CardSource.LOCAL for card in reliable)
    # unverified web card is in Other possibilities; invalid http web card dropped
    assert [card.title for card in other] == [
        "Similar Noodles",
        "Web Pad Thai",
    ]
    assert any(card.source is CardSource.WEB and card.source_tag == "From the web" for card in other)
    assert all(
        card.preference_evidence == ()
        for card in reliable + other
    )
    view = service.status_view(
        SearchExecutionResult(
            status=SearchExecutionStatus.IN_PROGRESS,
            path="recipe_name",
            query_id="q-pending",
            conversation_id="c1",
            account_id="a1",
            action="IN_PROGRESS",
        )
    )
    assert view.status is ResultSurfaceStatus.PENDING
    assert view.pending_operation_ref == "q-pending"


@pytest.fixture
def search_context(isolated_database_url):
    provider = FakeIdentityProvider()
    accounts = AccountService(isolated_database_url, provider)
    accounts.register("res@example.test", "secret-pass-1")
    session = accounts.verify_registration(
        "res@example.test", provider.last_otp_for("res@example.test")
    )
    conversation = ConversationService(isolated_database_url).create(session.account_id)
    return session.account_id, conversation.conversation_id


def test_results_paging_persists_dedupes_rejects_stale_and_foreign(
    search_context, isolated_database_url
):
    owner, cid = search_context
    candidates = tuple(
        _dish(str(i), f"Dish {i}", score=0.95 - i * 0.01)
        for i in range(1, 7)
    )
    searcher = lambda db, q, *, preferences: LocalDishSearchResponse(
        status=DishSearchStatus.SUCCESS,
        match_tier=DishMatchTier.PLAUSIBLE,
        snapshot_version="snap-1",
        had_plausible_local_dish=True,
        candidates=candidates,
    )
    app = SearchApplication(isolated_database_url, dish_searcher=searcher)
    submitted = app.submit(
        owner,
        cid,
        RecipeNameSearchStartRequest(recipe_name="Dish"),
        idempotency_key="results-1",
    )
    assert submitted.query_id is not None
    service = ResultsService(isolated_database_url)
    first = service.open(owner, submitted.query_id)
    assert first.status.status is ResultSurfaceStatus.RESULTS
    assert [c.title for c in first.local_cards] == ["Dish 1", "Dish 2", "Dish 3"]
    assert first.total_reliable_count == 6
    assert first.continuation_cursor is not None
    assert [c.title for c in first.web_cards] == []

    with pytest.raises(ResultNotFoundError):
        service.open("foreign-account", submitted.query_id)

    cursor = first.continuation_cursor
    second = service.next_page(owner, submitted.query_id, cursor)
    assert [c.title for c in second.local_cards] == ["Dish 4", "Dish 5", "Dish 6"]
    assert second.continuation_cursor is None
    with pytest.raises(ResultCursorError):
        service.next_page(owner, submitted.query_id, cursor)
    with pytest.raises(ResultCursorError):
        service.next_page(owner, submitted.query_id, "broken-cursor")

    # A new search supersedes the old generation; late page is rejected.
    first_again = service.open(owner, submitted.query_id)
    assert first_again.continuation_cursor is None
    # Re-open a fresh single-page scenario to obtain an unused cursor safely.
    candidates2 = candidates[:4]
    searcher2 = lambda db, q, *, preferences: LocalDishSearchResponse(
        status=DishSearchStatus.SUCCESS,
        match_tier=DishMatchTier.PLAUSIBLE,
        snapshot_version="snap-1",
        had_plausible_local_dish=True,
        candidates=candidates2,
    )
    app2 = SearchApplication(isolated_database_url, dish_searcher=searcher2)
    q1 = app2.submit(
        owner, cid, RecipeNameSearchStartRequest(recipe_name="Dish"),
        idempotency_key="results-2",
    )
    page1 = service.open(owner, q1.query_id)
    assert page1.continuation_cursor is not None
    app2.submit(
        owner, cid, RecipeNameSearchStartRequest(recipe_name="Dish"),
        idempotency_key="results-3",
    )
    with pytest.raises(ResultCursorError):
        service.next_page(owner, q1.query_id, page1.continuation_cursor)
    # Existing page data still intact after rejection.
    unchanged = service.open(owner, q1.query_id)
    assert len(unchanged.local_cards) == 3

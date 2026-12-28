"""Error-first tests for Feature 2/3/4/5 search start, preferences, and fallback."""

from __future__ import annotations

import pytest

from fridge_to_fork.accounts import AccountService, FakeIdentityProvider
from fridge_to_fork.conversations import ConversationService
from fridge_to_fork.ingredient_search.contracts import (
    CatalogCandidate,
    CatalogReason,
    CatalogResponse,
    CatalogStatus,
    IngredientResolution,
    PreferenceCriteria,
    PreferenceEvidence,
    PreferenceKey,
    PreferenceMatch,
    PreferenceValueStatus,
    RoleAssignment,
)
from fridge_to_fork.preferences import (
    PreferenceRevisionConflict,
    PreferenceService,
    PreferenceUpdate,
)
from fridge_to_fork.recipe_data.dish_search import (
    DishMatchTier,
    DishSearchStatus,
    LocalDishSearchResponse,
)
from fridge_to_fork.recipe_data.importer import stage_import
from fridge_to_fork.recipe_data.snapshots.promotion import promote_snapshot
from fridge_to_fork.recipe_data.web_recipes import (
    RawWebRecipeCandidate,
    SourcePermissionPolicy,
    TransientWebRecipeStore,
)
from fridge_to_fork.search_start import (
    CuisineValidationStatus,
    IngredientSearchStartRequest,
    RecipeNameSearchStartRequest,
    RelaxationConfirmation,
    RelaxationOptionKind,
    SearchApplication,
    SearchFormState,
    SearchIdempotencyConflict,
    SearchPath,
    SearchValidationError,
    TerminalSearchStatus,
    parse_typed_search_request,
    validate_cuisine_selection,
)
from fridge_to_fork.recipe_data.ingredient_catalog import (
    CuisineOption,
    CuisineOptionsResponse,
)


def _seed_snapshot(bundle_builder, database_url: str, version: str = "snap-search") -> None:
    written = bundle_builder.write(
        snapshot_version=version,
        source_rows=bundle_builder.default_source_rows(),
        nutrition_rows=bundle_builder.default_nutrition_rows(),
        gram_rows=bundle_builder.default_gram_rows(),
    )
    res = stage_import(database_url, written.request)
    assert res.status.value == "validated"
    promote_snapshot(database_url, version, approved_by="owner@demo")


@pytest.fixture
def actor(isolated_database_url):
    provider = FakeIdentityProvider()
    accounts = AccountService(isolated_database_url, provider)
    accounts.register("search@example.test", "secret-pass-1")
    session = accounts.verify_registration(
        "search@example.test", provider.last_otp_for("search@example.test")
    )
    conversations = ConversationService(isolated_database_url)
    conversation = conversations.create(session.account_id, "Search thread")
    return session.account_id, conversation.conversation_id


class FakeCatalog:
    def __init__(self, response: CatalogResponse | None = None) -> None:
        self.calls: list = []
        self.response = response
        self.raise_error = False

    def query_ingredient_candidates(self, query):
        self.calls.append(query)
        if self.raise_error:
            raise RuntimeError("catalogue down")
        assert self.response is not None
        return self.response


class FakeDishSearcher:
    def __init__(self, responses: dict[str, LocalDishSearchResponse]) -> None:
        self.calls: list[tuple[str, PreferenceCriteria]] = []
        self.responses = responses

    def __call__(self, database_url, dish_query, *, preferences):
        self.calls.append((dish_query, preferences))
        return self.responses[dish_query]


class FakeWebFallback:
    def __init__(self, candidates=(), error: Exception | None = None) -> None:
        self.calls: list[str] = []
        self.candidates = tuple(candidates)
        self.error = error

    def search_web_recipes(self, dish_query):
        self.calls.append(dish_query)
        if self.error is not None:
            raise self.error
        return self.candidates


def _catalog_response(
    *, status: CatalogStatus = CatalogStatus.SUCCESS, recognized=True
) -> CatalogResponse:
    if status is CatalogStatus.NO_MATCH:
        return CatalogResponse(
            status=CatalogStatus.NO_MATCH,
            reason=CatalogReason.PREFERENCE_NO_MATCH,
            snapshot_version="snap-fake",
            recognized_ingredients=(
                IngredientResolution(
                    raw_name="tomato",
                    canonical_name="tomato",
                    provenance="snapshot:snap-fake:canonical",
                ),
            ),
        )
    candidate = CatalogCandidate(
        recipe_id="recipe-1",
        source_srno="1",
        recipe_name="Tomato Soup",
        snapshot_version="snap-fake",
        ingredient_roles=(
            RoleAssignment(
                canonical_ingredient="tomato",
                role="ESSENTIAL",
                review_status="approved",
                confidence=0.95,
                provenance="snapshot:snap-fake:classifier",
            ),
        ),
        preference_evidence=(
            PreferenceEvidence(
                preference=PreferenceKey.DIET,
                match=PreferenceMatch.MATCH,
                value_status=PreferenceValueStatus.KNOWN,
                provenance="snapshot:snap-fake:diet-verified",
            ),
        ),
        provenance=("snapshot:snap-fake",),
    )
    return CatalogResponse(
        status=status,
        snapshot_version="snap-fake",
        recognized_ingredients=(
            IngredientResolution(
                raw_name="tomato",
                canonical_name="tomato",
                provenance="snapshot:snap-fake:canonical",
            ),
        )
        if recognized
        else (),
        candidates=(candidate,) if recognized else (),
    )


def test_form_state_blocks_empty_mismatched_and_clears_on_back_and_switch():
    state = SearchFormState()
    assert state.search_enabled is False
    assert state.confirm().validation_message
    assert state.select("ingredients").edit(ingredients_text="  ,  ").confirm().search_enabled is False
    ingredients = state.select(SearchPath.INGREDIENTS).edit(
        ingredients_text="tomato, onion", cuisine_id="Indian", cuisine_snapshot_version="snap-1"
    ).confirm()
    assert ingredients.search_enabled is True
    switched = ingredients.select(SearchPath.RECIPE_NAME)
    assert switched.ingredients_text == ""
    assert switched.cuisine_id is None
    assert switched.confirmed is False
    assert switched.edit(recipe_name="  Tomato Soup  ").confirm().to_typed_request().recipe_name == "Tomato Soup"
    assert ingredients.back() == SearchFormState()

    with pytest.raises(SearchValidationError):
        parse_typed_search_request("recipe_name", {"recipe_name": "Soup", "cuisine_id": "Indian"})
    with pytest.raises(SearchValidationError):
        parse_typed_search_request("ingredients", {"ingredients_text": "tomato", "recipe_name": "x"})
    with pytest.raises(ValueError):
        IngredientSearchStartRequest(ingredients_text="a" * 90)
    with pytest.raises(ValueError):
        IngredientSearchStartRequest(ingredients_text="tomato", cuisine_id="Indian")
    parsed = IngredientSearchStartRequest(ingredients_text=" tomato,, onion , Tomato ")
    assert parsed.ingredient_names == ("tomato", "onion")


def test_search_rejects_foreign_conversation_and_stale_preference_before_catalog(actor, isolated_database_url):
    owner, cid = actor
    catalog = FakeCatalog(_catalog_response())
    app = SearchApplication(isolated_database_url, catalog=catalog)
    request = IngredientSearchStartRequest(ingredients_text="tomato")
    with pytest.raises(Exception):
        app.submit("foreign-account", cid, request, idempotency_key="k1")
    assert catalog.calls == []

    with pytest.raises(PreferenceRevisionConflict):
        app.submit(owner, cid, request, idempotency_key="k2", expected_preference_revision=2)
    assert catalog.calls == []


def test_ingredient_search_is_idempotent_preserves_evidence_and_skips_model(actor, isolated_database_url):
    owner, cid = actor
    preferences = PreferenceService(isolated_database_url)
    preferences.update(owner, cid, 0, PreferenceUpdate(diet="vegetarian"))
    catalog = FakeCatalog(_catalog_response())
    app = SearchApplication(isolated_database_url, catalog=catalog)
    request = IngredientSearchStartRequest(ingredients_text="tomato")
    first = app.submit(owner, cid, request, idempotency_key="same-key")
    assert first.terminal_status is TerminalSearchStatus.SUCCESS
    assert first.preference_revision == 1
    assert first.generation == 1
    assert first.ingredient_outcome is not None
    assert first.ingredient_outcome.candidates[0].candidate.preference_evidence == _catalog_response().candidates[0].preference_evidence
    assert catalog.calls[0].preferences.diet.value == "vegetarian"

    second = app.submit(owner, cid, request, idempotency_key="same-key")
    assert second == first
    assert len(catalog.calls) == 1
    history = ConversationService(isolated_database_url).history(owner, cid)
    assert [m.role.value for m in history] == ["user", "assistant"]
    with pytest.raises(SearchIdempotencyConflict):
        app.submit(
            owner,
            cid,
            IngredientSearchStartRequest(ingredients_text="onion"),
            idempotency_key="same-key",
        )


def test_catalog_failure_is_not_no_match_and_retry_reuses_turn(actor, isolated_database_url):
    owner, cid = actor
    catalog = FakeCatalog(_catalog_response())
    catalog.raise_error = True
    app = SearchApplication(isolated_database_url, catalog=catalog)
    request = IngredientSearchStartRequest(ingredients_text="tomato")
    failed = app.submit(owner, cid, request, idempotency_key="retry-key")
    assert failed.terminal_status is TerminalSearchStatus.FAILED
    history = ConversationService(isolated_database_url).history(owner, cid)
    assert len(history) == 1

    catalog.raise_error = False
    retried = app.submit(owner, cid, request, idempotency_key="retry-key")
    assert retried.terminal_status is TerminalSearchStatus.SUCCESS
    assert retried.generation == 1
    assert len(catalog.calls) == 2
    history = ConversationService(isolated_database_url).history(owner, cid)
    assert len(history) == 2
    assert history[0].metadata["idempotency_key"] == "retry-key"


def test_failed_search_retry_rejects_changed_preferences(actor, isolated_database_url):
    owner, cid = actor
    catalog = FakeCatalog(_catalog_response())
    catalog.raise_error = True
    app = SearchApplication(isolated_database_url, catalog=catalog)
    preferences = PreferenceService(isolated_database_url)
    request = IngredientSearchStartRequest(ingredients_text="tomato")

    failed = app.submit(owner, cid, request, idempotency_key="retry-stale-pref")
    assert failed.terminal_status is TerminalSearchStatus.FAILED
    preferences.update(owner, cid, 0, PreferenceUpdate(diet="vegetarian"))

    with pytest.raises(PreferenceRevisionConflict):
        app.submit(owner, cid, request, idempotency_key="retry-stale-pref")
    assert len(catalog.calls) == 1

    catalog.raise_error = False
    fresh = app.submit(owner, cid, request, idempotency_key="retry-fresh-pref")
    assert fresh.terminal_status is TerminalSearchStatus.SUCCESS
    assert fresh.preference_revision == 1
    assert catalog.calls[-1].preferences.diet.value == "vegetarian"


def test_cuisine_validation_and_stale_selection():
    options = CuisineOptionsResponse(
        snapshot_version="snap-2",
        cuisines=(CuisineOption(cuisine_id="Indian", label="Indian", recipe_count=5),),
        available=True,
    )
    assert validate_cuisine_selection(None, None, options).status is CuisineValidationStatus.ANY
    assert validate_cuisine_selection("Indian", "snap-2", options).status is CuisineValidationStatus.VALID
    assert validate_cuisine_selection("Indian", "snap-1", options).status is CuisineValidationStatus.STALE
    assert validate_cuisine_selection("Thai", "snap-2", options).status is CuisineValidationStatus.INVALID
    unavailable = CuisineOptionsResponse(snapshot_version=None, cuisines=(), available=False)
    assert validate_cuisine_selection("Indian", "snap-2", unavailable).status is CuisineValidationStatus.UNAVAILABLE


def test_dish_preference_miss_never_calls_web_and_valid_relaxation_requires_confirmation(
    actor, isolated_database_url, bundle_builder
):
    owner, cid = actor
    _seed_snapshot(bundle_builder, isolated_database_url)
    preferences = PreferenceService(isolated_database_url)
    preferences.update(owner, cid, 0, PreferenceUpdate(diet="non-vegetarian", max_calories_per_serving=200))
    dish = LocalDishSearchResponse(
        status=DishSearchStatus.PREFERENCE_NO_MATCH,
        match_tier=DishMatchTier.PLAUSIBLE,
        snapshot_version="snap-search",
        had_plausible_local_dish=True,
        lowest_verified_relaxation_calories=350,
    )
    searcher = FakeDishSearcher({"Tomato Soup": dish})
    web = FakeWebFallback()
    app = SearchApplication(
        isolated_database_url,
        dish_searcher=searcher,
        web_fallback=web,
        web_admission=lambda _account, _conversation: True,
        transient_store=TransientWebRecipeStore(),
    )
    result = app.submit(
        owner,
        cid,
        RecipeNameSearchStartRequest(recipe_name="Tomato Soup"),
        idempotency_key="dish-pref",
    )
    assert result.terminal_status is TerminalSearchStatus.PREFERENCE_NO_MATCH
    assert web.calls == []
    assert result.relaxation_proposal_id is not None
    proposal = app.get_relaxation_proposal(owner, cid, result.relaxation_proposal_id)
    assert {o.kind for o in proposal.options} == {
        RelaxationOptionKind.CLEAR_DIET,
        RelaxationOptionKind.RAISE_CALORIES,
    }
    # Not automatically applied:
    assert preferences.get(owner, cid).diet.value == "non-vegetarian"

    declined = app.decline_relaxation(owner, cid, proposal.proposal_id)
    assert declined.status == "declined"
    assert preferences.get(owner, cid).revision == 1

    # Fresh proposal for confirmation binding tests.
    result2 = app.submit(
        owner,
        cid,
        RecipeNameSearchStartRequest(recipe_name="Tomato Soup"),
        idempotency_key="dish-pref-2",
        expected_preference_revision=1,
    )
    proposal2 = app.get_relaxation_proposal(owner, cid, result2.relaxation_proposal_id)
    with pytest.raises(PreferenceRevisionConflict):
        app.confirm_relaxation(
            owner,
            cid,
            RelaxationConfirmation(
                proposal_id=proposal2.proposal_id,
                option_kind=RelaxationOptionKind.RAISE_CALORIES,
                expected_preference_revision=99,
                expected_generation=proposal2.search_generation,
                expected_snapshot_version=proposal2.snapshot_version,
            ),
        )
    with pytest.raises(PreferenceRevisionConflict):
        app.confirm_relaxation(
            owner,
            cid,
            RelaxationConfirmation(
                proposal_id=proposal2.proposal_id,
                option_kind=RelaxationOptionKind.RAISE_CALORIES,
                expected_preference_revision=1,
                expected_generation=proposal2.search_generation,
                expected_snapshot_version="other-snapshot",
            ),
        )
    confirmed = app.confirm_relaxation(
        owner,
        cid,
        RelaxationConfirmation(
            proposal_id=proposal2.proposal_id,
            option_kind=RelaxationOptionKind.RAISE_CALORIES,
            expected_preference_revision=1,
            expected_generation=proposal2.search_generation,
            expected_snapshot_version=proposal2.snapshot_version,
        ),
    )
    assert confirmed.max_calories_per_serving == 350
    assert confirmed.diet.value == "non-vegetarian"
    assert confirmed.revision == 2


def _raw_web_candidate() -> RawWebRecipeCandidate:
    return RawWebRecipeCandidate(
        query_dish_name="Pad See Ew",
        title="Pad See Ew",
        source_url="https://recipes.example/pad-see-ew",
        ingredients=("200 g rice noodles", "2 tbsp soy sauce"),
        instructions=("Stir fry noodles.", "Add sauce and serve."),
        permission=SourcePermissionPolicy(
            display_permitted=True,
            cache_permitted=True,
            transient_detail_permitted=True,
            permission_basis="test fixture license",
        ),
    )


def test_genuine_local_miss_runs_single_web_fallback_and_marks_unverified(actor, isolated_database_url):
    owner, cid = actor
    miss = LocalDishSearchResponse(
        status=DishSearchStatus.NO_PLAUSIBLE_LOCAL_MATCH,
        match_tier=DishMatchTier.NONE,
        snapshot_version="snap-fake",
        had_plausible_local_dish=False,
    )
    searcher = FakeDishSearcher({"Pad See Ew": miss})
    web = FakeWebFallback([_raw_web_candidate()])
    store = TransientWebRecipeStore()
    app = SearchApplication(
        isolated_database_url,
        dish_searcher=searcher,
        web_fallback=web,
        transient_store=store,
        web_admission=lambda _account, _conversation: True,
        dns_resolver=lambda host: ("93.184.216.34",),
    )
    result = app.submit(
        owner,
        cid,
        RecipeNameSearchStartRequest(recipe_name="Pad See Ew"),
        idempotency_key="web-1",
    )
    assert result.terminal_status is TerminalSearchStatus.SUCCESS
    assert result.web_candidates[0].recipe.title == "Pad See Ew"
    assert result.web_candidates[0].recipe.source_tag == "From the web"
    assert result.web_candidates[0].unverified is False
    assert result.web_candidates[0].cache_key is not None
    assert len(web.calls) == 1

    # Retrying same key does not repeat external work.
    again = app.submit(
        owner, cid, RecipeNameSearchStartRequest(recipe_name="Pad See Ew"),
        idempotency_key="web-1",
    )
    assert again == result
    assert len(web.calls) == 1

    # With a strict filter active, same web candidate is unverified only.
    preferences = PreferenceService(isolated_database_url)
    preferences.update(owner, cid, 0, PreferenceUpdate(diet="vegetarian"))
    web2 = FakeWebFallback([_raw_web_candidate()])
    app2 = SearchApplication(
        isolated_database_url,
        dish_searcher=FakeDishSearcher({"Pad See Ew": miss}),
        web_fallback=web2,
        transient_store=TransientWebRecipeStore(),
        web_admission=lambda _account, _conversation: True,
        dns_resolver=lambda host: ("93.184.216.34",),
    )
    cautious = app2.submit(
        owner,
        cid,
        RecipeNameSearchStartRequest(recipe_name="Pad See Ew"),
        idempotency_key="web-2",
        expected_preference_revision=1,
    )
    assert cautious.web_candidates[0].unverified is True
    assert cautious.action == "SHOW_OTHER_POSSIBILITIES"


def test_web_provider_failure_and_invalid_extraction_are_distinct(actor, isolated_database_url):
    owner, cid = actor
    miss = LocalDishSearchResponse(
        status=DishSearchStatus.NO_PLAUSIBLE_LOCAL_MATCH,
        match_tier=DishMatchTier.NONE,
        snapshot_version="snap-fake",
        had_plausible_local_dish=False,
    )
    failed_app = SearchApplication(
        isolated_database_url,
        dish_searcher=FakeDishSearcher({"Pad See Ew": miss}),
        web_fallback=FakeWebFallback(error=RuntimeError("provider unavailable")),
        web_admission=lambda _account, _conversation: True,
    )
    failed = failed_app.submit(
        owner, cid, RecipeNameSearchStartRequest(recipe_name="Pad See Ew"),
        idempotency_key="web-fail",
    )
    assert failed.terminal_status is TerminalSearchStatus.WEB_PROVIDER_FAILURE

    rejected_candidate = _raw_web_candidate().model_copy(
        update={"permission": SourcePermissionPolicy(display_permitted=False)}
    )
    invalid_app = SearchApplication(
        isolated_database_url,
        dish_searcher=FakeDishSearcher({"Pad See Ew": miss}),
        web_fallback=FakeWebFallback([rejected_candidate]),
        transient_store=TransientWebRecipeStore(),
        web_admission=lambda _account, _conversation: True,
    )
    invalid = invalid_app.submit(
        owner, cid, RecipeNameSearchStartRequest(recipe_name="Pad See Ew"),
        idempotency_key="web-invalid",
        expected_preference_revision=0,
    )
    assert invalid.terminal_status is TerminalSearchStatus.WEB_INVALID_EXTRACTION

    no_result = failed_app.submit(
        owner, cid, RecipeNameSearchStartRequest(recipe_name="Pad See Ew"),
        idempotency_key="web-empty",
        expected_preference_revision=0,
    )
    assert no_result.terminal_status in {
        TerminalSearchStatus.WEB_NO_RESULTS,
        TerminalSearchStatus.WEB_PROVIDER_FAILURE,
    }

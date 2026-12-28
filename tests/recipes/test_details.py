"""Error-first tests for Feature 7 detail resolution, comparison, web details, and related content."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import psycopg
import pytest

from fridge_to_fork.accounts import AccountService, FakeIdentityProvider
from fridge_to_fork.conversations import ConversationService
from fridge_to_fork.ingredient_roles.classifier import FakeRoleClassifier
from fridge_to_fork.ingredient_search.contracts import (
    DietPreference,
    PreferenceCriteria,
    PreferenceValueStatus,
)
from fridge_to_fork.recipe_data.dish_search import (
    DishMatchTier,
    DishSearchStatus,
    LocalDishSearchResponse,
)
from fridge_to_fork.recipe_data.importer import stage_import
from fridge_to_fork.recipe_data.roles import (
    ClassificationRunRequest,
    run_role_classification,
)
from fridge_to_fork.recipe_data.snapshots.promotion import promote_snapshot
from fridge_to_fork.recipe_data.web_recipes import (
    RawWebRecipeCandidate,
    SourcePermissionPolicy,
    TransientWebRecipeStore,
)
from fridge_to_fork.recipes import (
    DetailStorageError,
    DetailUnavailableError,
    DetailValidationError,
    RecipeDetailService,
    SelectionExpiredError,
    SelectionHandleService,
    SelectionNotFoundError,
    collect_related_content,
)
from fridge_to_fork.search_start import (
    IngredientSearchStartRequest,
    RecipeNameSearchStartRequest,
    SearchApplication,
)


class FakeCatalog:
    def __init__(self, response):
        self.response = response

    def query_ingredient_candidates(self, query):
        return self.response


def _seed(bundle_builder, database_url: str, version: str = "snap-detail") -> None:
    written = bundle_builder.write(
        snapshot_version=version,
        source_rows=bundle_builder.default_source_rows(),
        nutrition_rows=bundle_builder.default_nutrition_rows(),
        gram_rows=bundle_builder.default_gram_rows(),
    )
    res = stage_import(database_url, written.request)
    assert res.status.value == "validated"
    run_role_classification(
        database_url,
        ClassificationRunRequest(
            snapshot_version=version,
            classifier_version="cls-v1",
            report_root=written.request.report_root,
        ),
        FakeRoleClassifier(),
    )
    promote_snapshot(database_url, version, approved_by="owner@demo")


@pytest.fixture
def account_context(isolated_database_url):
    provider = FakeIdentityProvider()
    accounts = AccountService(isolated_database_url, provider)
    accounts.register("detail@example.test", "secret-pass-1")
    session = accounts.verify_registration(
        "detail@example.test", provider.last_otp_for("detail@example.test")
    )
    conversation = ConversationService(isolated_database_url).create(session.account_id)
    return session.account_id, conversation.conversation_id


class FixedClock:
    def __init__(self) -> None:
        self.now = datetime(2026, 12, 24, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now


def _catalog_response(snapshot: str):
    from fridge_to_fork.ingredient_search.contracts import (
        CatalogCandidate,
        CatalogResponse,
        CatalogStatus,
        IngredientResolution,
        PreferenceEvidence,
        PreferenceKey,
        PreferenceMatch,
        RoleAssignment,
    )

    return CatalogResponse(
        status=CatalogStatus.SUCCESS,
        snapshot_version=snapshot,
        recognized_ingredients=(
            IngredientResolution(
                raw_name="Tomatoes",
                canonical_name="tomato",
                provenance=f"snapshot:{snapshot}:canonical",
            ),
            IngredientResolution(
                raw_name="onions",
                canonical_name="onion",
                provenance=f"snapshot:{snapshot}:canonical",
            ),
        ),
        candidates=(
            CatalogCandidate(
                recipe_id="recipe-1",
                source_srno="1",
                recipe_name="Tomato Soup",
                snapshot_version=snapshot,
                ingredient_roles=(
                    RoleAssignment(
                        canonical_ingredient="tomato",
                        role="ESSENTIAL",
                        review_status="approved",
                        confidence=0.95,
                        provenance=f"snapshot:{snapshot}:classifier",
                    ),
                    RoleAssignment(
                        canonical_ingredient="onion",
                        role="ESSENTIAL",
                        review_status="approved",
                        confidence=0.95,
                        provenance=f"snapshot:{snapshot}:classifier",
                    ),
                ),
                preference_evidence=(
                    PreferenceEvidence(
                        preference=PreferenceKey.DIET,
                        match=PreferenceMatch.MATCH,
                        value_status=PreferenceValueStatus.KNOWN,
                        provenance=f"snapshot:{snapshot}:diet-verified",
                    ),
                ),
                provenance=(f"snapshot:{snapshot}",),
            ),
        ),
    )


def _submit_ingredient_search(database_url, owner, cid, snapshot="snap-detail"):
    app = SearchApplication(
        database_url, catalog=FakeCatalog(_catalog_response(snapshot))
    )
    return app.submit(
        owner,
        cid,
        IngredientSearchStartRequest(ingredients_text="Tomatoes, Onions"),
        idempotency_key="detail-search-1",
    )


def test_local_selection_requires_valid_handle_and_bounded_ownership(
    account_context, isolated_database_url, bundle_builder
):
    owner, cid = account_context
    _seed(bundle_builder, isolated_database_url)
    submitted = _submit_ingredient_search(isolated_database_url, owner, cid)
    assert submitted.query_id is not None
    handles = SelectionHandleService(isolated_database_url)
    with pytest.raises(SelectionNotFoundError):
        handles.create_handle(
            "foreign-account",
            cid,
            query_id=submitted.query_id,
            candidate_id="local:snap-detail:1",
        )
    handle = handles.create_handle(
        owner,
        cid,
        query_id=submitted.query_id,
        candidate_id="local:snap-detail:1",
    )
    details = RecipeDetailService(isolated_database_url)
    with pytest.raises(SelectionNotFoundError):
        details.open_detail("foreign-account", cid, handle.handle_id)
    with pytest.raises(SelectionNotFoundError):
        details.open_detail(owner, "missing-conversation", handle.handle_id)
    with pytest.raises(SelectionNotFoundError):
        handles.create_handle(
            owner,
            cid,
            query_id=submitted.query_id,
            candidate_id="local:snap-detail:999",
        )

    # A new search supersedes the old selection generation.
    app = SearchApplication(
        isolated_database_url, catalog=FakeCatalog(_catalog_response("snap-detail"))
    )
    app.submit(
        owner,
        cid,
        IngredientSearchStartRequest(ingredients_text="tomato"),
        idempotency_key="detail-search-2",
    )
    with pytest.raises(SelectionExpiredError):
        details.open_detail(owner, cid, handle.handle_id)


def test_expired_selection_and_source_or_snapshot_mismatch_fail_safely(
    account_context, isolated_database_url, bundle_builder
):
    owner, cid = account_context
    _seed(bundle_builder, isolated_database_url)
    submitted = _submit_ingredient_search(isolated_database_url, owner, cid)
    clock = FixedClock()
    handles = SelectionHandleService(
        isolated_database_url, clock=clock, ttl_seconds=60
    )
    handle = handles.create_handle(
        owner,
        cid,
        query_id=submitted.query_id,
        candidate_id="local:snap-detail:1",
    )
    details = RecipeDetailService(isolated_database_url, clock=clock)
    view = details.open_detail(owner, cid, handle.handle_id)
    assert view.name == "Tomato Soup"
    clock.now = clock.now + timedelta(seconds=61)
    with pytest.raises(SelectionExpiredError):
        details.open_detail(owner, cid, handle.handle_id)

    # Tamper stored recipe reference: source/snapshot mismatch must not fall back
    # to card text or another recipe.
    handle2 = handles.create_handle(
        owner,
        cid,
        query_id=submitted.query_id,
        candidate_id="local:snap-detail:1",
    )
    with psycopg.connect(isolated_database_url) as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                "UPDATE app_selection_handle SET recipe_ref = recipe_ref || '{\"source\":\"web\"}'::jsonb WHERE handle_id = %s",
                (handle2.handle_id,),
            )
        conn.commit()
    with pytest.raises(DetailUnavailableError):
        details.open_detail(owner, cid, handle2.handle_id)

    handle3 = handles.create_handle(
        owner,
        cid,
        query_id=submitted.query_id,
        candidate_id="local:snap-detail:1",
    )
    with psycopg.connect(isolated_database_url) as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                "UPDATE app_selection_handle SET recipe_ref = jsonb_set(recipe_ref, '{snapshot_version}', '\"old-snapshot\"') WHERE handle_id = %s",
                (handle3.handle_id,),
            )
        conn.commit()
    with pytest.raises(DetailUnavailableError):
        details.open_detail(owner, cid, handle3.handle_id)

    # Database failure is bounded and distinct from an empty recipe.
    broken = RecipeDetailService(
        "postgresql://u:p@127.0.0.1:1/fridge_to_fork_test", clock=clock
    )
    with pytest.raises(DetailStorageError) as excinfo:
        broken.open_detail(owner, cid, handle3.handle_id)
    message = str(excinfo.value)
    assert "unable" in message.lower()
    assert "postgresql://" not in message
    assert "127.0.0.1" not in message


def test_local_detail_shows_record_comparison_canonical_and_substitutions(
    account_context, isolated_database_url, bundle_builder
):
    owner, cid = account_context
    _seed(bundle_builder, isolated_database_url)
    submitted = _submit_ingredient_search(isolated_database_url, owner, cid)
    handles = SelectionHandleService(isolated_database_url)
    handle = handles.create_handle(
        owner,
        cid,
        query_id=submitted.query_id,
        candidate_id="local:snap-detail:1",
    )
    details = RecipeDetailService(isolated_database_url)
    view = details.open_detail(owner, cid, handle.handle_id)
    assert view.source == "local"
    assert view.source_tag == "Local"
    assert view.snapshot_version == "snap-detail"
    assert view.steps
    assert view.comparison.mode == "have_need"
    have = {item.canonical_name.casefold() for item in view.comparison.have}
    need = {item.canonical_name.casefold() for item in view.comparison.need}
    assert "tomato" in have
    assert "onion" in have
    assert need == set()
    assert all(item.status != "NEED" for item in view.comparison.optional_missing)

    # Unknown/foreign user-ingredient context never leaks into another conversation.
    other_conv = ConversationService(isolated_database_url).create(owner)
    from fridge_to_fork.ingredient_search.contracts import IngredientResolution

    no_match_response = _catalog_response("snap-detail").model_copy(
        update={
            "recognized_ingredients": (
                IngredientResolution(
                    raw_name="Red Tomatoes",
                    canonical_name="tomato",
                    provenance="snapshot:snap-detail:canonical",
                ),
            )
        }
    )
    empty_app = SearchApplication(
        isolated_database_url, catalog=FakeCatalog(no_match_response)
    )
    empty_result = empty_app.submit(
        owner,
        other_conv.conversation_id,
        IngredientSearchStartRequest(ingredients_text="Red Tomatoes"),
        idempotency_key="detail-empty-context",
    )
    assert empty_result.query_id is not None
    assert empty_result.recognized_ingredient_names == ("tomato",)
    manual = handles.create_handle(
        owner,
        other_conv.conversation_id,
        query_id=empty_result.query_id,
        candidate_id="local:snap-detail:1",
    )
    missing_view = details.open_detail(owner, other_conv.conversation_id, manual.handle_id)
    assert [item.canonical_name.casefold() for item in missing_view.comparison.have] == [
        "tomato"
    ]
    assert {
        item.canonical_name.casefold() for item in missing_view.comparison.need
    } == {"onion"}
    assert all(item.substitutable for item in missing_view.comparison.need)
    # Substitutions only for needed ingredients and only curated data.
    needed = missing_view.comparison.need[0]
    subs = details.suggest_substitute(
        owner, other_conv.conversation_id, manual.handle_id, needed.canonical_name
    )
    if needed.canonical_name.casefold() == "onion":
        assert {s.substitute for s in subs} == {"shallots", "leek (white and light green parts)"}
    else:
        assert subs == ()
    with pytest.raises(DetailValidationError):
        details.suggest_substitute(
            owner, other_conv.conversation_id, manual.handle_id, "nonexistent-ingredient"
        )


def test_dish_path_detail_is_plain_and_unavailable_fields_never_zero(
    account_context, isolated_database_url, bundle_builder
):
    owner, cid = account_context
    _seed(bundle_builder, isolated_database_url)
    from fridge_to_fork.recipe_data.dish_search import search_local_dishes

    app = SearchApplication(
        isolated_database_url,
        dish_searcher=lambda db, q, *, preferences: search_local_dishes(
            db, q, preferences=preferences
        ),
    )
    submitted = app.submit(
        owner,
        cid,
        RecipeNameSearchStartRequest(recipe_name="Tomato Soup"),
        idempotency_key="dish-detail-1",
    )
    assert submitted.query_id is not None
    handles = SelectionHandleService(isolated_database_url)
    handle = handles.create_handle(
        owner,
        cid,
        query_id=submitted.query_id,
        candidate_id="local:snap-detail:1",
    )
    details = RecipeDetailService(isolated_database_url)
    view = details.open_detail(owner, cid, handle.handle_id)
    assert view.comparison.mode == "plain"
    assert view.comparison.have == () and view.comparison.need == ()
    assert view.comparison.all_ingredients
    with pytest.raises(DetailValidationError):
        details.suggest_substitute(owner, cid, handle.handle_id, "tomato")
    # Missing nutrition is Unavailable, never 0.
    assert view.nutrition.calories.status in {
        PreferenceValueStatus.KNOWN,
        PreferenceValueStatus.ESTIMATED,
        PreferenceValueStatus.UNAVAILABLE,
    }
    if view.nutrition.calories.status is PreferenceValueStatus.UNAVAILABLE:
        assert view.nutrition.calories.value is None


def _raw_web_candidate(
    *, cache_permitted: bool, display_permitted: bool = True, transient_permitted: bool = True
) -> RawWebRecipeCandidate:
    return RawWebRecipeCandidate(
        query_dish_name="Pad See Ew",
        title="Pad See Ew",
        source_url="https://recipes.example/pad-see-ew",
        ingredients=("200 g rice noodles", "2 tbsp soy sauce"),
        instructions=("Stir fry noodles.", "Add sauce and serve."),
        permission=SourcePermissionPolicy(
            display_permitted=display_permitted,
            cache_permitted=cache_permitted,
            transient_detail_permitted=transient_permitted,
            permission_basis="test fixture license" if display_permitted else "",
        ),
    )


def _submit_web(database_url, owner, cid, key, *, store, clock, candidate):
    miss = LocalDishSearchResponse(
        status=DishSearchStatus.NO_PLAUSIBLE_LOCAL_MATCH,
        match_tier=DishMatchTier.NONE,
        snapshot_version="snap-detail",
        had_plausible_local_dish=False,
    )

    class Web:
        def search_web_recipes(self, dish_query):
            return (candidate,)

    app = SearchApplication(
        database_url,
        dish_searcher=lambda db, q, *, preferences: miss,
        web_fallback=Web(),
        transient_store=store,
        web_admission=lambda _account, _conversation: True,
        dns_resolver=lambda host: ("93.184.216.34",),
        clock=clock,
    )
    return app.submit(
        owner,
        cid,
        RecipeNameSearchStartRequest(recipe_name="Pad See Ew"),
        idempotency_key=key,
    )


def test_web_cached_and_transient_details_have_web_tag_and_fail_safely(
    account_context, isolated_database_url, bundle_builder
):
    owner, cid = account_context
    _seed(bundle_builder, isolated_database_url)
    clock = FixedClock()
    store = TransientWebRecipeStore(default_ttl_seconds=60)
    cached_result = _submit_web(
        isolated_database_url,
        owner,
        cid,
        "web-detail-cache",
        store=store,
        clock=clock,
        candidate=_raw_web_candidate(cache_permitted=True),
    )
    assert cached_result.web_candidates[0].cache_key is not None
    handles = SelectionHandleService(isolated_database_url, clock=clock)
    handle = handles.create_handle(
        owner,
        cid,
        query_id=cached_result.query_id,
        candidate_id=f"web:{cached_result.web_candidates[0].cache_key}",
    )
    details = RecipeDetailService(
        isolated_database_url, transient_store=store, clock=clock
    )
    web_view = details.open_detail(owner, cid, handle.handle_id)
    assert web_view.source == "web"
    assert web_view.source_tag == "From the web"
    assert web_view.source_url == "https://recipes.example/pad-see-ew"
    assert web_view.steps == ("Stir fry noodles.", "Add sauce and serve.")
    assert web_view.comparison.mode == "plain"
    assert web_view.nutrition.calories.status is PreferenceValueStatus.UNAVAILABLE
    with pytest.raises(DetailValidationError):
        details.suggest_substitute(owner, cid, handle.handle_id, "rice noodles")

    # Cache expiry -> unavailable, never a local substitute (handle still valid).
    with psycopg.connect(isolated_database_url) as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                "UPDATE permitted_web_recipe_cache SET expires_at = %s",
                (clock.now - timedelta(seconds=1),),
            )
        conn.commit()
    with pytest.raises(DetailUnavailableError):
        details.open_detail(owner, cid, handle.handle_id)

    # Transient-only candidate opens before expiry, then fails after expiry.
    transient_result = _submit_web(
        isolated_database_url,
        owner,
        cid,
        "web-detail-transient",
        store=store,
        clock=clock,
        candidate=_raw_web_candidate(cache_permitted=False),
    )
    ref = transient_result.web_candidates[0].transient_ref
    assert ref is not None
    handle2 = handles.create_handle(
        owner,
        cid,
        query_id=transient_result.query_id,
        candidate_id=f"web:{ref}",
    )
    transient_view = details.open_detail(owner, cid, handle2.handle_id)
    assert transient_view.source_tag == "From the web"
    clock.now = clock.now + timedelta(seconds=61)
    with pytest.raises(DetailUnavailableError):
        details.open_detail(owner, cid, handle2.handle_id)

    # Source mismatch on web handle fails.
    handle3 = handles.create_handle(
        owner, cid, query_id=transient_result.query_id, candidate_id=f"web:{ref}"
    )
    with psycopg.connect(isolated_database_url) as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                "UPDATE app_selection_handle SET source = 'local', recipe_ref = jsonb_set(recipe_ref, '{source}', '\"local\"') WHERE handle_id = %s",
                (handle3.handle_id,),
            )
        conn.commit()
    with pytest.raises(DetailUnavailableError):
        details.open_detail(owner, cid, handle3.handle_id)


def test_related_content_caps_deduplicates_and_drops_invalid_or_failed_results():
    class Tools:
        def find_articles(self, recipe_name):
            return [
                {"title": "Good A", "url": "https://example.org/a"},
                {"title": "Good A", "url": "https://example.org/a"},
                {"title": "Insecure", "url": "http://example.org/b"},
                {"title": "Script", "url": "javascript:alert(1)"},
                {"title": "Oversized", "url": "https://example.org/" + "x" * 3000},
                {"title": "", "url": "https://example.org/c"},
                {"title": "Good C", "url": "https://example.org/c"},
                {"title": "Good D", "url": "https://example.org/d"},
            ]

        def find_videos(self, recipe_name):
            raise RuntimeError("videos unavailable")

    related = collect_related_content(
        "Tomato Soup", Tools(), dns_resolver=lambda host: ("93.184.216.34",)
    )
    assert [link.title for link in related.articles] == ["Good A", "Good C"]
    assert all(link.url.startswith("https://") for link in related.articles)
    assert related.videos == ()
    assert related.present is True

    class EmptyTools:
        def find_articles(self, recipe_name):
            return ()

        def find_videos(self, recipe_name):
            return [{"title": "Bad", "url": "http://example.org/v"}]

    omitted = collect_related_content(
        "Tomato Soup", EmptyTools(), dns_resolver=lambda host: ("93.184.216.34",)
    )
    assert omitted.present is False

"""Feature 10 Slice 4: two-chain wiring against real test-database features."""

from __future__ import annotations

from datetime import UTC, datetime

from fridge_to_fork.agent_tools import (
    AgentService,
    FakeLLM,
    ReplyStatus,
    ToolName,
    ToolStatus,
)
from fridge_to_fork.ingredient_roles.classifier import FakeRoleClassifier
from fridge_to_fork.ingredient_search.contracts import DietPreference
from fridge_to_fork.preferences import (
    PreferenceService,
    PreferenceUpdate,
)
from fridge_to_fork.recipe_data.dish_search import (
    DishSearchStatus,
    LocalDishSearchResponse,
)
from fridge_to_fork.recipe_data.ingredient_catalog import (
    SnapshotIngredientCatalogProvider,
)
from fridge_to_fork.recipe_data.web_recipes import (
    RawWebRecipeCandidate,
    SourcePermissionPolicy,
    TransientWebRecipeStore,
)
from fridge_to_fork.search_start import (
    IngredientSearchStartRequest,
    RecipeNameSearchStartRequest,
)


def _web_candidate(
    *,
    query: str = "Pad See Ew",
    url: str = "https://recipes.example/pad-see-ew",
    display_permitted: bool = True,
    cache_permitted: bool = True,
) -> RawWebRecipeCandidate:
    return RawWebRecipeCandidate(
        query_dish_name=query,
        title=query,
        source_url=url,
        ingredients=("200 g rice noodles", "2 tbsp soy sauce"),
        instructions=("Stir fry noodles.", "Add sauce and serve."),
        permission=SourcePermissionPolicy(
            display_permitted=display_permitted,
            cache_permitted=cache_permitted,
            transient_detail_permitted=True,
            permission_basis="test fixture license" if display_permitted else "",
        ),
    )


class CountingWeb:
    def __init__(self, *, candidates=(), error: Exception | None = None):
        self.candidates = tuple(candidates)
        self.error = error
        self.calls: list[str] = []

    def search_web_recipes(self, dish_query: str):
        self.calls.append(dish_query)
        if self.error is not None:
            raise self.error
        return self.candidates


class RelatedTools:
    def __init__(self):
        self.article_calls: list[str] = []
        self.video_calls: list[str] = []

    def find_articles(self, recipe_name: str):
        self.article_calls.append(recipe_name)
        return (
            {
                "title": "Tomato Soup article",
                "url": "https://recipes.example/articles/tomato-soup",
            },
            {"title": "Bad link", "url": "http://recipes.example/insecure"},
        )

    def find_videos(self, recipe_name: str):
        self.video_calls.append(recipe_name)
        return (
            {
                "title": "Tomato Soup video",
                "url": "https://recipes.example/videos/tomato-soup",
            },
        )


def test_ingredient_chain_end_to_end_with_saved_labels_comparison_substitute_related(
    seeded_agent_env, monkeypatch
):
    def fail_classifier(*_args, **_kwargs):
        raise AssertionError("classifier must not be called at request time")

    # Seed already trained; request paths must never invoke classification.
    monkeypatch.setattr(FakeRoleClassifier, "classify_recipe", fail_classifier)

    related = RelatedTools()
    model = FakeLLM()
    service = AgentService(
        seeded_agent_env.database_url,
        model=model,
        related_tools=related,
        dns_resolver=lambda host: ("93.184.216.34",),
    )
    reply = service.submit_typed(
        seeded_agent_env.owner,
        seeded_agent_env.cid,
        IngredientSearchStartRequest(ingredients_text="tomato"),
        idempotency_key="agent-ingredients-1",
    )
    assert reply.status is ReplyStatus.SUCCESS
    assert reply.path.value == "ingredients"
    assert reply.query_id is not None
    assert reply.cards
    card = next(card for card in reply.cards if card.title == "Tomato Soup")
    assert card.candidate_id == f"local:{seeded_agent_env.snapshot}:1"
    assert reply.tool_results[0].tool is ToolName.FIND_BY_INGREDIENTS
    assert reply.tool_results[0].status is ToolStatus.SUCCESS
    assert model.call_count == 0

    detail = service.open_recipe(
        seeded_agent_env.owner,
        seeded_agent_env.cid,
        query_id=reply.query_id,
        candidate_id=card.candidate_id,
        idempotency_key="agent-detail-1",
        substitute_ingredient="onion",
        include_related=True,
    )
    assert detail.status is ReplyStatus.SUCCESS
    assert detail.detail is not None
    assert detail.detail.name == "Tomato Soup"
    assert detail.detail.source == "local"
    assert detail.detail.comparison.mode == "have_need"
    have = {item.canonical_name.casefold() for item in detail.detail.comparison.have}
    need = {item.canonical_name.casefold() for item in detail.detail.comparison.need}
    assert "tomato" in have
    assert "onion" in need

    tools = [result.tool for result in detail.tool_results]
    assert tools == [
        ToolName.GET_RECIPE,
        ToolName.GET_ESSENTIAL_OPTIONAL,
        ToolName.COMPARE_INGREDIENTS,
        ToolName.SUGGEST_SUBSTITUTE,
        ToolName.FIND_ARTICLES,
        ToolName.FIND_VIDEOS,
    ]
    assert all(result.status is ToolStatus.SUCCESS for result in detail.tool_results)

    labels_result = detail.tool_results[1]
    assert labels_result.data is not None
    assert labels_result.data["generated_at_request_time"] is False
    labels = {item["canonical_name"]: item for item in labels_result.data["labels"]}
    assert labels["tomato"]["role"] == "ESSENTIAL"
    assert labels["tomato"]["review_status"] == "approved"

    compare_result = detail.tool_results[2]
    assert compare_result.data is not None
    assert compare_result.data["comparison"]["mode"] == "have_need"
    assert "onion" in {
        item["canonical_name"].casefold()
        for item in compare_result.data["comparison"]["need"]
    }

    substitute_result = detail.tool_results[3]
    assert substitute_result.data is not None
    substitutes = {
        item["substitute"] for item in substitute_result.data["suggestions"]
    }
    assert {"shallots", "leek (white and light green parts)"} <= substitutes
    assert detail.facts["substitutions"]
    assert detail.facts["labels"]
    assert detail.facts["comparison"]

    assert related.article_calls == ["Tomato Soup"]
    assert related.video_calls == ["Tomato Soup"]
    assert [link["kind"] for link in detail.links] == ["article", "video"]
    assert all(link["url"].startswith("https://") for link in detail.links)
    assert detail.facts["links"] == list(detail.links)
    assert model.call_count == 0


def test_dish_local_hit_and_preference_only_no_match_never_call_web(
    seeded_agent_env,
):
    web = CountingWeb(candidates=(_web_candidate(),))
    service = AgentService(
        seeded_agent_env.database_url,
        web_fallback=web,
        web_admission=lambda _account, _conversation: True,
        dns_resolver=lambda host: ("93.184.216.34",),
    )
    local = service.submit_typed(
        seeded_agent_env.owner,
        seeded_agent_env.cid,
        RecipeNameSearchStartRequest(recipe_name="Tomato Soup"),
        idempotency_key="dish-local-hit",
    )
    assert local.status is ReplyStatus.SUCCESS
    assert any(card.title == "Tomato Soup" for card in local.cards)
    assert web.calls == []
    assert service.registry.call_count(ToolName.FIND_RECIPE_WEB) == 0

    PreferenceService(seeded_agent_env.database_url).update(
        seeded_agent_env.owner,
        seeded_agent_env.cid,
        0,
        PreferenceUpdate(max_calories_per_serving=50),
    )
    no_match = service.submit_typed(
        seeded_agent_env.owner,
        seeded_agent_env.cid,
        RecipeNameSearchStartRequest(recipe_name="Tomato Soup"),
        idempotency_key="dish-preference-miss",
    )
    assert no_match.status is ReplyStatus.NO_MATCH
    assert no_match.reason == "PREFERENCE_NO_MATCH"
    assert no_match.cards == ()
    assert web.calls == []
    assert service.registry.call_count(ToolName.FIND_RECIPE_WEB) == 0


def test_genuine_local_miss_calls_web_once_and_detail_works_from_web(
    seeded_agent_env,
):
    web = CountingWeb(candidates=(_web_candidate(),))
    store = TransientWebRecipeStore()
    service = AgentService(
        seeded_agent_env.database_url,
        web_fallback=web,
        web_admission=lambda _account, _conversation: True,
        transient_store=store,
        dns_resolver=lambda host: ("93.184.216.34",),
    )
    reply = service.submit_typed(
        seeded_agent_env.owner,
        seeded_agent_env.cid,
        RecipeNameSearchStartRequest(recipe_name="Pad See Ew"),
        idempotency_key="dish-genuine-miss",
    )
    assert reply.status is ReplyStatus.SUCCESS
    assert web.calls == ["Pad See Ew"]
    assert service.registry.call_count(ToolName.FIND_BY_DISH) == 1
    assert service.registry.call_count(ToolName.FIND_RECIPE_WEB) == 1
    web_cards = [card for card in reply.cards if card.source.value == "web"]
    assert len(web_cards) == 1
    assert web_cards[0].title == "Pad See Ew"
    assert web_cards[0].source_tag == "From the web"
    assert web_cards[0].source_url == "https://recipes.example/pad-see-ew"
    assert reply.facts["search_path"] == "recipe_name"

    detail = service.open_recipe(
        seeded_agent_env.owner,
        seeded_agent_env.cid,
        query_id=reply.query_id,
        candidate_id=web_cards[0].candidate_id,
        idempotency_key="web-detail-1",
        include_related=False,
    )
    assert detail.status is ReplyStatus.SUCCESS
    assert detail.detail is not None
    assert detail.detail.source == "web"
    assert detail.detail.source_tag == "From the web"
    assert detail.detail.name == "Pad See Ew"
    tool_names = [result.tool for result in detail.tool_results]
    assert tool_names == [
        ToolName.GET_RECIPE,
        ToolName.GET_ESSENTIAL_OPTIONAL,
        ToolName.COMPARE_INGREDIENTS,
    ]
    labels = detail.tool_results[1]
    assert labels.status is ToolStatus.NO_MATCH
    assert labels.reason == "WEB_LABELS_UNAVAILABLE"


def test_stale_superseded_revision_is_discarded_and_rapid_edits_converge(
    seeded_agent_env,
):
    base_catalog = SnapshotIngredientCatalogProvider(seeded_agent_env.database_url)
    prefs = PreferenceService(seeded_agent_env.database_url)

    class ConcurrentPreferenceEditCatalog:
        def __init__(self):
            self.calls = 0

        def query_ingredient_candidates(self, query):
            self.calls += 1
            result = base_catalog.query_ingredient_candidates(query)
            if self.calls == 1:
                # Simulate another tab changing preferences while the query runs.
                prefs.update(
                    seeded_agent_env.owner,
                    seeded_agent_env.cid,
                    0,
                    PreferenceUpdate(diet=DietPreference.VEGETARIAN),
                )
            return result

    catalog = ConcurrentPreferenceEditCatalog()
    service = AgentService(
        seeded_agent_env.database_url,
        catalog=catalog,
    )
    stale = service.submit_typed(
        seeded_agent_env.owner,
        seeded_agent_env.cid,
        IngredientSearchStartRequest(ingredients_text="tomato"),
        idempotency_key="concurrent-rev-0",
    )
    assert stale.status is ReplyStatus.STALE
    assert stale.reason == "STALE_SUPERSEDED"
    assert stale.cards == ()
    assert stale.tool_results == ()
    assert stale.facts == {}
    assert catalog.calls == 1
    current = prefs.get(seeded_agent_env.owner, seeded_agent_env.cid)
    assert current.revision == 1

    # A follow-up preference edit reruns the active request under the latest
    # revision and converges on a current result (revision 2).
    converged = service.update_preferences(
        seeded_agent_env.owner,
        seeded_agent_env.cid,
        expected_revision=1,
        update=PreferenceUpdate(diet=DietPreference.ANY),
        idempotency_key="rerun-rev-2",
    )
    assert converged.status is ReplyStatus.SUCCESS
    assert converged.preference_revision == 2
    assert converged.cards
    assert prefs.get(seeded_agent_env.owner, seeded_agent_env.cid).revision == 2
    active = service.search.get_active_search(
        seeded_agent_env.owner, seeded_agent_env.cid
    )
    assert active is not None
    assert active["preference_revision"] == 2
    assert service.search.get_result(
        seeded_agent_env.owner, converged.query_id
    ).preference_revision == 2


def test_owning_feature_failures_map_to_distinct_taxonomy_not_empty_success(
    seeded_agent_env,
):
    class BrokenCatalog:
        def query_ingredient_candidates(self, query):
            raise RuntimeError("catalog backend down")

    failing_catalog_service = AgentService(
        seeded_agent_env.database_url,
        catalog=BrokenCatalog(),
    )
    catalog_reply = failing_catalog_service.submit_typed(
        seeded_agent_env.owner,
        seeded_agent_env.cid,
        IngredientSearchStartRequest(ingredients_text="tomato"),
        idempotency_key="broken-catalog",
    )
    assert catalog_reply.status is ReplyStatus.UNAVAILABLE
    assert catalog_reply.cards == ()
    assert catalog_reply.tool_results[0].status is ToolStatus.UNAVAILABLE
    assert catalog_reply.tool_results[0].reason == "CATALOG_QUERY_FAILURE"

    def broken_dish_search(*_args, **_kwargs):
        raise RuntimeError("dish catalogue down")

    dish_service = AgentService(
        seeded_agent_env.database_url,
        dish_searcher=broken_dish_search,
    )
    dish_reply = dish_service.submit_typed(
        seeded_agent_env.owner,
        seeded_agent_env.cid,
        RecipeNameSearchStartRequest(recipe_name="Tomato Soup"),
        idempotency_key="broken-dish",
    )
    assert dish_reply.status is ReplyStatus.UNAVAILABLE
    assert dish_reply.cards == ()
    assert dish_reply.tool_results[0].status is ToolStatus.UNAVAILABLE
    assert dish_reply.tool_results[0].reason == "DISH_SEARCH_FAILURE"
    assert dish_service.registry.call_count(ToolName.FIND_RECIPE_WEB) == 0

    # Dish search that returns the owning feature's UNAVAILABLE response.
    unavailable_dish_service = AgentService(
        seeded_agent_env.database_url,
        dish_searcher=lambda *_a, **_k: LocalDishSearchResponse(
            status=DishSearchStatus.UNAVAILABLE
        ),
    )
    unavailable_reply = unavailable_dish_service.submit_typed(
        seeded_agent_env.owner,
        seeded_agent_env.cid,
        RecipeNameSearchStartRequest(recipe_name="Tomato Soup"),
        idempotency_key="unavailable-dish",
    )
    assert unavailable_reply.status is ReplyStatus.UNAVAILABLE
    assert unavailable_reply.cards == ()
    assert unavailable_reply.tool_results[0].status is ToolStatus.UNAVAILABLE
    assert (
        unavailable_dish_service.registry.call_count(ToolName.FIND_RECIPE_WEB)
        == 0
    )


def test_web_provider_failure_and_invalid_extraction_are_distinct(seeded_agent_env):
    failing = CountingWeb(error=RuntimeError("web provider offline"))
    service = AgentService(
        seeded_agent_env.database_url,
        web_fallback=failing,
        web_admission=lambda _account, _conversation: True,
        dns_resolver=lambda host: ("93.184.216.34",),
    )
    reply = service.submit_typed(
        seeded_agent_env.owner,
        seeded_agent_env.cid,
        RecipeNameSearchStartRequest(recipe_name="Pad See Ew"),
        idempotency_key="web-provider-fail",
    )
    assert reply.status is ReplyStatus.PROVIDER_FAILURE
    assert reply.reason == "WEB_PROVIDER_FAILURE"
    assert reply.cards == ()
    assert failing.calls == ["Pad See Ew"]
    assert [r.status for r in reply.tool_results] == [
        ToolStatus.NO_MATCH,
        ToolStatus.PROVIDER_FAILURE,
    ]

    rejected = CountingWeb(
        candidates=(_web_candidate(display_permitted=False),)
    )
    invalid_service = AgentService(
        seeded_agent_env.database_url,
        web_fallback=rejected,
        web_admission=lambda _account, _conversation: True,
        dns_resolver=lambda host: ("93.184.216.34",),
    )
    invalid = invalid_service.submit_typed(
        seeded_agent_env.owner,
        seeded_agent_env.cid,
        RecipeNameSearchStartRequest(recipe_name="Pad See Ew"),
        idempotency_key="web-invalid-extraction",
    )
    assert invalid.status is ReplyStatus.VALIDATION_ERROR
    assert invalid.reason == "WEB_INVALID_EXTRACTION"
    assert invalid.cards == ()
    assert rejected.calls == ["Pad See Ew"]
    assert invalid.tool_results[1].status is ToolStatus.VALIDATION_ERROR
    assert invalid.tool_results[1].reason == "WEB_INVALID_EXTRACTION"
    assert invalid.tool_results[1].data is None

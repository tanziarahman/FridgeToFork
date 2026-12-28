"""Agent dispatch must persist relaxation proposals for preference-only misses."""

from __future__ import annotations

from fridge_to_fork.agent_tools import AgentService, ReplyStatus
from fridge_to_fork.preferences import PreferenceService, PreferenceUpdate
from fridge_to_fork.recipe_data.dish_search import (
    DishMatchTier,
    DishSearchStatus,
    LocalDishSearchResponse,
)
from fridge_to_fork.search_start import (
    RecipeNameSearchStartRequest,
    RelaxationConfirmation,
    RelaxationOptionKind,
)


def test_dish_preference_miss_creates_confirmable_calorie_relaxation(
    seeded_agent_env,
):
    preferences = PreferenceService(seeded_agent_env.database_url)
    preferences.update(
        seeded_agent_env.owner,
        seeded_agent_env.cid,
        0,
        PreferenceUpdate(max_calories_per_serving=200),
    )

    def dish_searcher(database_url, dish_query, *, preferences):
        return LocalDishSearchResponse(
            status=DishSearchStatus.PREFERENCE_NO_MATCH,
            match_tier=DishMatchTier.PLAUSIBLE,
            snapshot_version=seeded_agent_env.snapshot,
            had_plausible_local_dish=True,
            lowest_verified_relaxation_calories=350,
        )

    service = AgentService(
        seeded_agent_env.database_url, dish_searcher=dish_searcher
    )
    reply = service.submit_typed(
        seeded_agent_env.owner,
        seeded_agent_env.cid,
        RecipeNameSearchStartRequest(recipe_name="Tomato Soup"),
        idempotency_key="agent-dish-relaxation",
    )
    assert reply.status is ReplyStatus.NO_MATCH
    result = service.search.get_result(seeded_agent_env.owner, reply.query_id)
    assert result.relaxation_proposal_id is not None

    proposal = service.search.get_relaxation_proposal(
        seeded_agent_env.owner,
        seeded_agent_env.cid,
        result.relaxation_proposal_id,
    )
    options = {option.kind: option for option in proposal.options}
    assert set(options) == {RelaxationOptionKind.RAISE_CALORIES}
    assert options[RelaxationOptionKind.RAISE_CALORIES].proposed_value == 350

    confirmed = service.search.confirm_relaxation(
        seeded_agent_env.owner,
        seeded_agent_env.cid,
        RelaxationConfirmation(
            proposal_id=proposal.proposal_id,
            option_kind=RelaxationOptionKind.RAISE_CALORIES,
            expected_preference_revision=proposal.preference_revision,
            expected_generation=proposal.search_generation,
            expected_snapshot_version=proposal.snapshot_version,
        ),
    )
    assert confirmed.max_calories_per_serving == 350
    assert confirmed.revision == 2

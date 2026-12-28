"""Large local search results must stay usable under the tool-size guardrail."""

from __future__ import annotations

import fridge_to_fork.agent_tools.adapters as adapters_module
import fridge_to_fork.agent_tools.registry as registry_module
from fridge_to_fork.agent_tools import AgentService, ReplyStatus, ToolStatus
from fridge_to_fork.search_start import IngredientSearchStartRequest


def test_oversized_search_result_is_offloaded_and_still_returns_cards(
    seeded_agent_env, monkeypatch
):
    monkeypatch.setattr(adapters_module, "MAX_TOOL_RESULT_BYTES", 200)
    monkeypatch.setattr(registry_module, "MAX_TOOL_RESULT_BYTES", 200)

    service = AgentService(seeded_agent_env.database_url)
    reply = service.submit_typed(
        seeded_agent_env.owner,
        seeded_agent_env.cid,
        IngredientSearchStartRequest(ingredients_text="tomato"),
        idempotency_key="agent-offload-1",
    )

    assert reply.status is ReplyStatus.SUCCESS
    assert reply.query_id is not None
    assert reply.cards
    tool_result = reply.tool_results[0]
    assert tool_result.status is ToolStatus.SUCCESS
    assert tool_result.data == {"search_result_ref": reply.query_id}

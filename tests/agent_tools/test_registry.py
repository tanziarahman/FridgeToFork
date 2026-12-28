"""Feature 10 Slice 2: registry contracts, validation, authorization, taxonomy."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from fridge_to_fork.agent_tools import (
    AgentService,
    FakeLLM,
    ReplyStatus,
    RequestEnvelope,
    RevisionRef,
    ToolName,
    ToolRegistry,
    ToolResult,
    ToolStatus,
    failure_summary,
)
from fridge_to_fork.agent_tools.contracts import MAX_TOOL_RESULT_BYTES
from fridge_to_fork.agent_tools.fakes import (
    FakeToolImplementation,
    fake_tool_implementations,
)
from fridge_to_fork.search_start import RecipeNameSearchStartRequest


def _envelope() -> RequestEnvelope:
    return RequestEnvelope(
        account_id="acct-1",
        conversation_id="conv-1",
        idempotency_key="idem-1",
        correlation_id="corr-1",
        generation=2,
        preference_revision=3,
        query_id="query-1",
    )


def _allow_all(_account_id: str, _conversation_id: str) -> bool:
    return True


def _valid_args(tool: ToolName) -> dict[str, str]:
    if tool is ToolName.FIND_BY_INGREDIENTS:
        return {"ingredients_text": "tomato, onion"}
    if tool in {
        ToolName.FIND_BY_DISH,
        ToolName.FIND_RECIPE_WEB,
        ToolName.FIND_ARTICLES,
        ToolName.FIND_VIDEOS,
    }:
        return {"recipe_name": "Tomato Soup"}
    if tool is ToolName.SUGGEST_SUBSTITUTE:
        return {"handle_id": "sel-abc123", "ingredient": "onion"}
    return {"handle_id": "sel-abc123"}


def test_unknown_tool_and_malformed_arguments_rejected_before_dispatch():
    fakes = fake_tool_implementations()
    registry = ToolRegistry(fakes, authorize=_allow_all)
    envelope = _envelope()

    unknown = registry.dispatch(envelope, "delete_everything", {})
    assert unknown.status is ToolStatus.VALIDATION_ERROR
    assert unknown.reason == "UNKNOWN_TOOL"
    assert unknown.data is None

    extra = registry.dispatch(
        envelope,
        ToolName.FIND_BY_DISH,
        {"recipe_name": "Tomato Soup", "unexpected": True},
    )
    assert extra.status is ToolStatus.VALIDATION_ERROR
    assert extra.reason == "INVALID_ARGUMENTS"
    assert extra.data is None

    malformed = registry.dispatch(envelope, ToolName.GET_RECIPE, "not-a-mapping")
    assert malformed.status is ToolStatus.VALIDATION_ERROR
    assert malformed.reason == "INVALID_ARGUMENTS"

    bad_name = registry.dispatch(
        envelope, ToolName.FIND_BY_DISH, {"recipe_name": "   "}
    )
    assert bad_name.status is ToolStatus.VALIDATION_ERROR
    assert bad_name.reason == "INVALID_ARGUMENTS"

    assert registry.dispatch_log == ()
    assert all(fake.call_count == 0 for fake in fakes.values())


def test_foreign_or_missing_conversation_rejected_before_validation_and_dispatch():
    fake = FakeToolImplementation(ToolName.FIND_BY_DISH)
    checked: list[tuple[str, str]] = []

    def authorize(account_id: str, conversation_id: str) -> bool:
        checked.append((account_id, conversation_id))
        return False

    registry = ToolRegistry({ToolName.FIND_BY_DISH: fake}, authorize=authorize)
    envelope = _envelope()

    # Even malformed arguments must not be inspected before ownership rejection.
    result = registry.dispatch(
        envelope, ToolName.FIND_BY_DISH, {"recipe_name": "", "extra": 1}
    )
    assert result.status is ToolStatus.UNAUTHORIZED
    assert result.reason == "CONVERSATION_NOT_AUTHORIZED"
    assert result.data is None
    assert fake.call_count == 0
    assert registry.dispatch_log == ()
    assert checked == [("acct-1", "conv-1")]

    missing = registry.dispatch(None, ToolName.FIND_BY_DISH, {})
    assert missing.status is ToolStatus.UNAUTHORIZED
    assert missing.reason == "MISSING_ENVELOPE"

    # An authorization dependency crash fails closed.
    def broken_authorize(_a: str, _c: str) -> bool:
        raise RuntimeError("auth store down")

    broken = ToolRegistry(
        {ToolName.FIND_BY_DISH: fake}, authorize=broken_authorize
    ).dispatch(envelope, ToolName.FIND_BY_DISH, {"recipe_name": "Soup"})
    assert broken.status is ToolStatus.UNAUTHORIZED
    assert fake.call_count == 0


def test_registry_without_authorization_callback_fails_closed():
    fakes = fake_tool_implementations()
    registry = ToolRegistry(fakes)

    result = registry.dispatch(
        _envelope(), ToolName.FIND_BY_DISH, {"recipe_name": "Soup"}
    )

    assert result.status is ToolStatus.UNAUTHORIZED
    assert result.reason == "CONVERSATION_NOT_AUTHORIZED"
    assert result.data is None
    assert registry.dispatch_log == ()
    assert all(fake.call_count == 0 for fake in fakes.values())


def test_all_nine_tools_dispatch_with_fixtures_and_non_success_carries_no_data():
    fakes = fake_tool_implementations()
    registry = ToolRegistry(fakes, authorize=_allow_all)
    envelope = _envelope()

    for tool in ToolName:
        result = registry.dispatch(envelope, tool, _valid_args(tool))
        assert result.tool is tool
        assert result.status is ToolStatus.SUCCESS
        assert result.data is not None
        assert result.data["fixture"] is True
        assert result.data["tool"] == tool.value
        assert result.revision_ref.preference_revision == 3
        assert result.revision_ref.generation == 2
        assert result.revision_ref.query_id == "query-1"

    assert len(registry.dispatch_log) == 9
    assert all(fake.call_count == 1 for fake in fakes.values())
    assert all(registry.call_count(tool) == 1 for tool in ToolName)


def test_taxonomy_statuses_are_distinct_and_non_success_cannot_hide_data():
    statuses = [
        ToolStatus.SUCCESS,
        ToolStatus.NO_MATCH,
        ToolStatus.VALIDATION_ERROR,
        ToolStatus.UNAUTHORIZED,
        ToolStatus.PROVIDER_FAILURE,
        ToolStatus.UNAVAILABLE,
        ToolStatus.STALE,
    ]
    with pytest.raises(ValidationError):
        ToolResult(status=ToolStatus.SUCCESS)
    for status in statuses:
        if status is ToolStatus.SUCCESS:
            continue
        with pytest.raises(ValidationError):
            ToolResult(status=status, data={"leak": True})
        assert failure_summary(status)

    summaries = {failure_summary(status) for status in statuses[1:]}
    assert len(summaries) == len(statuses[1:])

    scripted = fake_tool_implementations(
        {
            ToolName.FIND_BY_DISH: [
                ToolResult(status=status, reason=f"REASON_{status.value}")
                for status in statuses
                if status is not ToolStatus.SUCCESS
            ]
        }
    )
    registry = ToolRegistry(scripted, authorize=_allow_all)
    seen: set[ToolStatus] = set()
    for _ in statuses[1:]:
        result = registry.dispatch(
            _envelope(), ToolName.FIND_BY_DISH, {"recipe_name": "Soup"}
        )
        assert result.data is None
        assert result.status in statuses[1:]
        seen.add(result.status)
    assert seen == set(statuses[1:])


def test_registry_rejects_oversized_malformed_or_mismatched_tool_results():
    class RawImplementation:
        def __init__(self, value):
            self.value = value
            self.call_count = 0

        def __call__(self, envelope, arguments):
            self.call_count += 1
            return self.value

    oversized = RawImplementation(
        ToolResult(
            status=ToolStatus.SUCCESS,
            data={"x": "a" * (MAX_TOOL_RESULT_BYTES + 1)},
        )
    )
    result = ToolRegistry(
        {ToolName.FIND_BY_DISH: oversized}, authorize=_allow_all
    ).dispatch(_envelope(), ToolName.FIND_BY_DISH, {"recipe_name": "Soup"})
    assert result.status is ToolStatus.UNAVAILABLE
    assert result.reason == "TOOL_RESULT_TOO_LARGE"
    assert result.data is None

    raw = RawImplementation("not a ToolResult")
    result = ToolRegistry(
        {ToolName.FIND_BY_DISH: raw}, authorize=_allow_all
    ).dispatch(_envelope(), ToolName.FIND_BY_DISH, {"recipe_name": "Soup"})
    assert result.status is ToolStatus.UNAVAILABLE
    assert result.reason == "INVALID_TOOL_RESULT"

    wrong = RawImplementation(
        ToolResult(
            tool=ToolName.FIND_VIDEOS,
            status=ToolStatus.SUCCESS,
            data={"fixture": True},
        )
    )
    result = ToolRegistry(
        {ToolName.FIND_BY_DISH: wrong}, authorize=_allow_all
    ).dispatch(_envelope(), ToolName.FIND_BY_DISH, {"recipe_name": "Soup"})
    assert result.status is ToolStatus.UNAVAILABLE
    assert result.reason == "TOOL_RESULT_MISMATCH"
    assert result.data is None


def test_registry_rejects_non_serializable_success_payload():
    class UnserializableImplementation:
        def __call__(self, envelope, arguments):
            return ToolResult(
                tool=ToolName.FIND_BY_DISH,
                status=ToolStatus.SUCCESS,
                data={"value": object()},
            )

    result = ToolRegistry(
        {ToolName.FIND_BY_DISH: UnserializableImplementation()},
        authorize=_allow_all,
    ).dispatch(_envelope(), ToolName.FIND_BY_DISH, {"recipe_name": "Soup"})
    assert result.status is ToolStatus.UNAVAILABLE
    assert result.reason == "TOOL_RESULT_NOT_SERIALIZABLE"
    assert result.data is None


def test_implementation_exception_maps_to_bounded_failure_not_success():
    def crashing(envelope, arguments):
        raise RuntimeError("provider leaked sensitive detail")

    result = ToolRegistry(
        {ToolName.FIND_BY_DISH: crashing}, authorize=_allow_all
    ).dispatch(_envelope(), ToolName.FIND_BY_DISH, {"recipe_name": "Soup"})
    assert result.status is ToolStatus.UNAVAILABLE
    assert result.reason == "TOOL_EXCEPTION"
    assert result.data is None


def test_typed_dish_submission_dispatches_with_zero_model_calls(empty_agent_env):
    fakes = fake_tool_implementations()
    model = FakeLLM()
    service = AgentService(
        empty_agent_env.database_url,
        tools=fakes,
        model=model,
    )
    reply = service.submit_typed(
        empty_agent_env.owner,
        empty_agent_env.cid,
        RecipeNameSearchStartRequest(recipe_name="Tomato Soup"),
        idempotency_key="typed-dish-1",
    )
    assert reply.status is ReplyStatus.SUCCESS
    assert reply.intent_source == "typed"
    assert reply.query_id is not None
    assert reply.generation == 1
    assert fakes[ToolName.FIND_BY_DISH].call_count == 1
    assert fakes[ToolName.FIND_RECIPE_WEB].call_count == 0
    assert len(service.registry.dispatch_log) == 1
    assert reply.tool_results[0].tool is ToolName.FIND_BY_DISH
    assert reply.tool_results[0].data is not None
    assert reply.tool_results[0].data["fixture"] is True
    assert model.interpret_calls == 0
    assert model.phrase_calls == 0
    assert model.call_count == 0


def test_typed_submission_maps_tool_taxonomy_to_distinct_rendered_outcomes(
    empty_agent_env,
):
    outcomes = {
        ToolStatus.NO_MATCH: ReplyStatus.NO_MATCH,
        ToolStatus.VALIDATION_ERROR: ReplyStatus.VALIDATION_ERROR,
        ToolStatus.PROVIDER_FAILURE: ReplyStatus.PROVIDER_FAILURE,
        ToolStatus.UNAVAILABLE: ReplyStatus.UNAVAILABLE,
        ToolStatus.STALE: ReplyStatus.STALE,
    }
    for index, (tool_status, expected_reply) in enumerate(outcomes.items()):
        fakes = fake_tool_implementations(
            {
                ToolName.FIND_BY_DISH: [
                    ToolResult(status=tool_status, reason=f"FAIL_{tool_status.value}")
                ]
            }
        )
        model = FakeLLM()
        service = AgentService(
            empty_agent_env.database_url,
            tools=fakes,
            model=model,
        )
        reply = service.submit_typed(
            empty_agent_env.owner,
            empty_agent_env.cid,
            RecipeNameSearchStartRequest(recipe_name=f"Soup {index}"),
            idempotency_key=f"taxonomy-{index}",
        )
        assert reply.status is expected_reply
        assert reply.cards == ()
        assert reply.detail is None
        assert all(r.data is None for r in reply.tool_results)
        assert model.call_count == 0

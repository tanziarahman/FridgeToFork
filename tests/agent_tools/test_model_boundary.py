"""Feature 10 Slice 3: fake model boundary, intent validation, clarification, phrasing."""

from __future__ import annotations

import pytest

from fridge_to_fork.agent_tools import (
    AgentService,
    FakeLLM,
    ReplyStatus,
    ToolName,
    ToolResult,
    ToolStatus,
)
from fridge_to_fork.agent_tools.fakes import fake_tool_implementations
from fridge_to_fork.conversations import (
    ConversationService,
    MessageRole,
)
from fridge_to_fork.search_start import SearchPath


class RecordingLLM(FakeLLM):
    def __init__(self, *, events=None, **kwargs):
        super().__init__(**kwargs)
        self.events = events if events is not None else []

    def interpret_intent(self, *, context, user_text):
        self.events.append("interpret_intent")
        return super().interpret_intent(context=context, user_text=user_text)

    def phrase_explanation(self, *, context, tool_results):
        self.events.append("phrase_explanation")
        return super().phrase_explanation(
            context=context, tool_results=tool_results
        )


@pytest.mark.parametrize(
    "proposal",
    [
        {"path": "ingredients", "ingredients_text": "tomato", "tool": "find_recipe_web"},
        {"path": "ingredients", "ingredients_text": "tomato", "unexpected": 1},
        {"path": "unknown", "ingredients_text": "tomato"},
        {"path": "recipe_name", "recipe_name": "   "},
        {"ingredients_text": "tomato"},
        "not-a-structured-proposal",
        ["tomato"],
        None,
    ],
)
def test_malformed_or_unknown_field_intent_is_validation_error_with_zero_dispatches(
    empty_agent_env, proposal
):
    fakes = fake_tool_implementations()
    model = FakeLLM(intents=[proposal])
    service = AgentService(
        empty_agent_env.database_url,
        tools=fakes,
        model=model,
    )
    reply = service.submit_free_form(
        empty_agent_env.owner,
        empty_agent_env.cid,
        "show me tomato recipes",
        idempotency_key="bad-intent-1",
    )
    assert reply.status is ReplyStatus.VALIDATION_ERROR
    assert reply.intent_source == "free_form"
    assert reply.reason == "INVALID_INTENT"
    assert reply.tool_results == ()
    assert reply.cards == ()
    assert service.registry.dispatch_log == ()
    assert all(fake.call_count == 0 for fake in fakes.values())
    assert model.interpret_calls == 1
    assert model.phrase_calls == 0


def test_ambiguous_intent_asks_clarification_with_zero_dispatches(empty_agent_env):
    fakes = fake_tool_implementations()
    model = FakeLLM(
        intents=[
            {
                "clarification": True,
                "clarification_question": "Do you want to search ingredients or a dish name?",
            }
        ]
    )
    service = AgentService(
        empty_agent_env.database_url,
        tools=fakes,
        model=model,
    )
    reply = service.submit_free_form(
        empty_agent_env.owner,
        empty_agent_env.cid,
        "tomato",
        idempotency_key="clarify-1",
    )
    assert reply.status is ReplyStatus.CLARIFICATION
    assert reply.clarification_question == (
        "Do you want to search ingredients or a dish name?"
    )
    assert reply.message == reply.clarification_question
    assert reply.tool_results == ()
    assert service.registry.dispatch_log == ()
    assert all(fake.call_count == 0 for fake in fakes.values())
    assert model.phrase_calls == 0


def test_invented_link_ranking_and_nutrition_never_reach_reply(
    empty_agent_env,
):
    fakes = fake_tool_implementations(
        {
            ToolName.FIND_BY_INGREDIENTS: [
                {
                    "fixture": True,
                    "ranks": ["tomato soup"],
                    "note": "deterministic fixture",
                }
            ]
        }
    )
    invented = (
        "These results come from the recipe tools. "
        "Top ranked is Tomato Soup at https://evil.example/recipe with 250 calories. "
        "I recommend the vegan option and [click](https://evil.example/x)."
    )
    model = FakeLLM(
        intents=[{"path": "ingredients", "ingredients_text": "tomato"}],
        explanations=[invented],
    )
    service = AgentService(
        empty_agent_env.database_url,
        tools=fakes,
        model=model,
    )
    reply = service.submit_free_form(
        empty_agent_env.owner,
        empty_agent_env.cid,
        "what can I make with tomato?",
        idempotency_key="invented-1",
    )
    assert reply.status is ReplyStatus.SUCCESS
    text = reply.visible_text
    for forbidden in (
        "https://",
        "evil.example",
        "Top ranked",
        "250 calories",
        "I recommend",
        "[click]",
    ):
        assert forbidden not in text
    assert "invented" not in reply.facts
    assert reply.links == ()
    assert "links" not in reply.facts
    # The safe sentence is kept; it adds no facts beyond the tool fields.
    assert text == "These results come from the recipe tools."


def test_failure_explanation_cannot_claim_success(empty_agent_env):
    fakes = fake_tool_implementations(
        {
            ToolName.FIND_BY_INGREDIENTS: [
                ToolResult(status=ToolStatus.NO_MATCH, reason="NO_MATCH")
            ]
        }
    )
    model = FakeLLM(
        intents=[{"path": "ingredients", "ingredients_text": "tomato"}],
        explanations=["Here are the recipes I found for you!"],
    )
    service = AgentService(
        empty_agent_env.database_url,
        tools=fakes,
        model=model,
    )
    reply = service.submit_free_form(
        empty_agent_env.owner,
        empty_agent_env.cid,
        "tomato",
        idempotency_key="failure-phrasing",
    )
    assert reply.status is ReplyStatus.NO_MATCH
    assert "Here are" not in reply.explanation
    assert reply.cards == ()


def test_context_is_conversation_scoped_bounded_and_isolated(empty_agent_env):
    database_url = empty_agent_env.database_url
    conversations = ConversationService(database_url)
    other = conversations.create(empty_agent_env.owner)
    conversations.append_message(
        empty_agent_env.owner,
        other.conversation_id,
        MessageRole.USER,
        "TOP_SECRET_OTHER_CONVERSATION",
        {},
    )
    for index in range(12):
        conversations.append_message(
            empty_agent_env.owner,
            empty_agent_env.cid,
            MessageRole.USER,
            f"message-{index} " + ("x" * 50),
            {},
        )

    model = FakeLLM(
        intents=[
            {
                "clarification": True,
                "clarification_question": "Which ingredients do you have?",
            }
        ]
    )
    service = AgentService(
        empty_agent_env.database_url, model=model
    )
    reply = service.submit_free_form(
        empty_agent_env.owner,
        empty_agent_env.cid,
        "help me cook",
        idempotency_key="context-1",
    )
    assert reply.status is ReplyStatus.CLARIFICATION
    assert len(model.contexts_seen) == 1
    context = model.contexts_seen[0]
    assert context
    assert len(context) <= 8
    assert sum(len(item["content"]) for item in context) <= 4000
    rendered = "\n".join(item["content"] for item in context)
    assert "TOP_SECRET_OTHER_CONVERSATION" not in rendered
    assert "message-11" in rendered
    assert "message-0" not in rendered


def test_valid_free_form_intent_dispatches_then_phrases_successful_tool_fields(
    empty_agent_env,
):
    events: list[str] = []
    fakes = fake_tool_implementations()
    original_fake = fakes[ToolName.FIND_BY_INGREDIENTS]

    def recording_tool(envelope, arguments):
        events.append("dispatch_find_by_ingredients")
        return original_fake(envelope, arguments)

    fakes[ToolName.FIND_BY_INGREDIENTS] = recording_tool  # type: ignore[assignment]
    model = RecordingLLM(
        events=events,
        intents=[{"path": "ingredients", "ingredients_text": "tomato, onion"}],
        explanations=["The validated ingredient search completed."],
    )
    service = AgentService(
        empty_agent_env.database_url,
        tools=fakes,
        model=model,
    )
    reply = service.submit_free_form(
        empty_agent_env.owner,
        empty_agent_env.cid,
        "I have tomatoes and onions",
        idempotency_key="free-form-ok-1",
    )
    assert reply.status is ReplyStatus.SUCCESS
    assert reply.path is SearchPath.INGREDIENTS
    assert reply.intent_source == "free_form"
    assert reply.explanation == "The validated ingredient search completed."
    assert reply.message == reply.explanation
    assert events == [
        "interpret_intent",
        "dispatch_find_by_ingredients",
        "phrase_explanation",
    ]
    assert service.registry.call_count(ToolName.FIND_BY_INGREDIENTS) == 1
    assert service.registry.call_count(ToolName.FIND_RECIPE_WEB) == 0
    seen = model.tool_results_seen[0]
    assert len(seen) == 1
    assert seen[0].tool is ToolName.FIND_BY_INGREDIENTS
    assert seen[0].status is ToolStatus.SUCCESS
    assert seen[0].data is not None
    assert seen[0].data["fixture"] is True


def test_model_provider_outage_is_distinct_failure_with_zero_dispatches(
    empty_agent_env,
):
    class RaisingLLM(FakeLLM):
        def interpret_intent(self, *, context, user_text):
            self.interpret_calls += 1
            raise RuntimeError("model provider unavailable")

    fakes = fake_tool_implementations()
    model = RaisingLLM()
    service = AgentService(
        empty_agent_env.database_url,
        tools=fakes,
        model=model,
    )
    reply = service.submit_free_form(
        empty_agent_env.owner,
        empty_agent_env.cid,
        "tomato",
        idempotency_key="llm-outage",
    )
    assert reply.status is ReplyStatus.PROVIDER_FAILURE
    assert reply.reason == "MODEL_PROVIDER_FAILURE"
    assert reply.tool_results == ()
    assert service.registry.dispatch_log == ()
    assert all(fake.call_count == 0 for fake in fakes.values())


def test_phrasing_failure_keeps_tool_backed_results(empty_agent_env):
    class PhrasingFails(FakeLLM):
        def phrase_explanation(self, *, context, tool_results):
            self.phrase_calls += 1
            self.tool_results_seen.append(tuple(tool_results))
            raise RuntimeError("phrasing provider unavailable")

    fakes = fake_tool_implementations()
    model = PhrasingFails(
        intents=[{"path": "ingredients", "ingredients_text": "tomato"}]
    )
    service = AgentService(
        empty_agent_env.database_url,
        tools=fakes,
        model=model,
    )
    reply = service.submit_free_form(
        empty_agent_env.owner,
        empty_agent_env.cid,
        "tomato",
        idempotency_key="phrasing-outage",
    )
    assert reply.status is ReplyStatus.SUCCESS
    assert reply.tool_results and reply.tool_results[0].status is ToolStatus.SUCCESS
    assert reply.explanation == "Recipe results are shown from the validated search data."
    assert model.phrase_calls == 1

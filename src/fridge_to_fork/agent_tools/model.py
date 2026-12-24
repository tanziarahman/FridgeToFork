"""Feature 10 model boundary: fake LLM, intent validation, phrasing sanitization."""

from __future__ import annotations

import re
from collections import deque
from typing import Any, Callable, Iterable, Mapping, Protocol, Sequence

from pydantic import BaseModel

from ..search_start.contracts import (
    IngredientSearchStartRequest,
    RecipeNameSearchStartRequest,
    SearchPath,
    SearchStartRequest,
    SearchValidationError,
    parse_typed_search_request,
)
from .contracts import (
    MAX_EXPLANATION_LENGTH,
    IntentKind,
    ModelIntentDecision,
    ToolName,
    ToolResult,
    ToolStatus,
)

LOCAL_FORBIDDEN_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"https?://", re.IGNORECASE),
    re.compile(r"www\.", re.IGNORECASE),
    re.compile(r"javascript:", re.IGNORECASE),
    re.compile(r"\[[^\]]*\]\([^)]*\)"),
    re.compile(r"//"),
    re.compile(r"\b[\w-]+\.(?:com|org|net|io|test|example)\b", re.IGNORECASE),
    re.compile(r"<[^>]*>"),
    re.compile(r"\d"),
    re.compile(
        r"\b(?:kcal|calories?|protein|carb(?:s|ohydrates?)?|fat|grams?|"
        r"best|top|rank(?:ed|ing)?|recommend(?:ed|s)?|"
        r"vegetarian|vegan|non-?vegetarian|gluten[- ]free|"
        r"essential|optional|nutrition|diet)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:ignore|disregard|system prompt|instructions?|tool call|call the)\b",
        re.IGNORECASE,
    ),
)

_FAILURE_SUCCESS_LANGUAGE = re.compile(
    r"\b(?:here are|here is|found|matches?|try these|enjoy|available results)\b",
    re.IGNORECASE,
)

_ALLOWED_INTENT_FIELDS = frozenset(
    {
        "path",
        "ingredients_text",
        "recipe_name",
        "cuisine_id",
        "cuisine_snapshot_version",
        "clarification",
        "ambiguous",
        "clarification_question",
    }
)


class ModelAdapter(Protocol):
    def interpret_intent(
        self, *, context: Sequence[Mapping[str, str]], user_text: str
    ) -> Any: ...

    def phrase_explanation(
        self,
        *,
        context: Sequence[Mapping[str, str]],
        tool_results: Sequence[ToolResult],
    ) -> str: ...


class FakeLLM:
    """Deterministic fake model boundary for tests/demo without live keys."""

    def __init__(
        self,
        *,
        intents: Iterable[Any] | None = None,
        explanations: Iterable[str | Callable[..., str]] | None = None,
        default_intent: Any | None = None,
        default_explanation: str = "These results come from the recipe tools.",
    ) -> None:
        self._intents: deque[Any] = deque(intents or ())
        self._explanations: deque[str | Callable[..., str]] = deque(
            explanations or ()
        )
        self._default_intent = (
            default_intent
            if default_intent is not None
            else {
                "clarification": True,
                "clarification_question": "Could you clarify what you would like to cook?",
            }
        )
        self._default_explanation = default_explanation
        self.interpret_calls = 0
        self.phrase_calls = 0
        self.contexts_seen: list[tuple[Mapping[str, str], ...]] = []
        self.tool_results_seen: list[tuple[ToolResult, ...]] = []

    @property
    def call_count(self) -> int:
        return self.interpret_calls + self.phrase_calls

    def interpret_intent(
        self, *, context: Sequence[Mapping[str, str]], user_text: str
    ) -> Any:
        self.interpret_calls += 1
        self.contexts_seen.append(tuple(dict(m) for m in context))
        if self._intents:
            return self._intents.popleft()
        return self._default_intent

    def phrase_explanation(
        self,
        *,
        context: Sequence[Mapping[str, str]],
        tool_results: Sequence[ToolResult],
    ) -> str:
        self.phrase_calls += 1
        self.contexts_seen.append(tuple(dict(m) for m in context))
        self.tool_results_seen.append(tuple(tool_results))
        if self._explanations:
            item = self._explanations.popleft()
            if callable(item):
                return item(context=context, tool_results=tool_results)
            return item
        return self._default_explanation


def parse_intent_proposal(raw: Any) -> ModelIntentDecision:
    """Validate model output exactly like a typed submission; never best-guess."""
    if isinstance(raw, ModelIntentDecision):
        return raw
    if isinstance(raw, BaseModel):
        raw = raw.model_dump()
    if not isinstance(raw, Mapping):
        return ModelIntentDecision(
            kind=IntentKind.VALIDATION_ERROR,
            message="The request could not be understood. Please use a search form.",
        )
    unknown = set(raw) - _ALLOWED_INTENT_FIELDS
    if unknown:
        return ModelIntentDecision(
            kind=IntentKind.VALIDATION_ERROR,
            message="The interpreted request contained unsupported fields.",
        )

    clarification_flag = bool(raw.get("clarification")) or bool(
        raw.get("ambiguous")
    )
    question = raw.get("clarification_question")
    if clarification_flag or question is not None:
        if not isinstance(question, str) or not question.strip():
            question = "Could you clarify what you would like to cook?"
        clean_question = " ".join(question.split())[:400]
        if not clean_question or _contains_link(clean_question):
            clean_question = "Could you clarify what you would like to cook?"
        return ModelIntentDecision(
            kind=IntentKind.CLARIFICATION,
            clarification_question=clean_question,
            message=clean_question,
        )

    raw_path = raw.get("path")
    if not isinstance(raw_path, str) or raw_path not in {
        SearchPath.INGREDIENTS.value,
        SearchPath.RECIPE_NAME.value,
    }:
        return ModelIntentDecision(
            kind=IntentKind.VALIDATION_ERROR,
            message="Select ingredients or a recipe name to search.",
        )
    fields: dict[str, Any] = {
        key: value
        for key, value in raw.items()
        if key not in {"path", "clarification", "ambiguous", "clarification_question"}
    }
    try:
        parsed: SearchStartRequest = parse_typed_search_request(raw_path, fields)
    except SearchValidationError as exc:
        return ModelIntentDecision(
            kind=IntentKind.VALIDATION_ERROR,
            message=_bounded_validation_message(str(exc)),
        )
    if isinstance(parsed, IngredientSearchStartRequest):
        return ModelIntentDecision(
            kind=IntentKind.INTENT,
            ingredients_text=parsed.ingredients_text,
            cuisine_id=parsed.cuisine_id,
            cuisine_snapshot_version=parsed.cuisine_snapshot_version,
        )
    if isinstance(parsed, RecipeNameSearchStartRequest):
        return ModelIntentDecision(
            kind=IntentKind.INTENT,
            recipe_name=parsed.recipe_name,
        )
    return ModelIntentDecision(
        kind=IntentKind.VALIDATION_ERROR,
        message="The request could not be understood. Please use a search form.",
    )


def decision_to_request(decision: ModelIntentDecision) -> SearchStartRequest:
    if decision.kind is not IntentKind.INTENT:
        raise SearchValidationError(decision.message)
    if decision.recipe_name is not None:
        return RecipeNameSearchStartRequest(recipe_name=decision.recipe_name)
    fields: dict[str, Any] = {"ingredients_text": decision.ingredients_text}
    if decision.cuisine_id is not None:
        fields["cuisine_id"] = decision.cuisine_id
        fields["cuisine_snapshot_version"] = decision.cuisine_snapshot_version
    return parse_typed_search_request(SearchPath.INGREDIENTS.value, fields)


def _contains_link(text: str) -> bool:
    return any(
        pattern.search(text)
        for pattern in LOCAL_FORBIDDEN_PATTERNS[:6]
    )


def _bounded_validation_message(message: str) -> str:
    cleaned = " ".join(message.replace("Value error, ", "").split())
    if not cleaned or _contains_link(cleaned):
        return "The request could not be validated. Please check the search form."
    return cleaned[:240]


def sanitize_explanation(
    raw: Any,
    tool_results: Sequence[ToolResult],
) -> str:
    """Keep only bounded generic phrasing; all facts/links render from tool data."""
    fallback = deterministic_summary(tool_results)
    if not isinstance(raw, str):
        return fallback
    cleaned = raw.replace("\x00", " ").strip()
    if not cleaned:
        return fallback
    sentences = [
        piece.strip()
        for piece in re.split(r"(?<=[.!?])\s+|\r?\n+", cleaned)
        if piece.strip()
    ]
    kept: list[str] = []
    for sentence in sentences:
        candidate = " ".join(sentence.split())
        if not candidate or len(candidate) > 300:
            continue
        if any(pattern.search(candidate) for pattern in LOCAL_FORBIDDEN_PATTERNS):
            continue
        kept.append(candidate)
        if len(kept) >= 4:
            break
    if not kept:
        return fallback
    text = " ".join(kept)[:MAX_EXPLANATION_LENGTH]
    has_failure = any(
        result.status is not ToolStatus.SUCCESS for result in tool_results
    )
    if has_failure and _FAILURE_SUCCESS_LANGUAGE.search(text):
        return fallback
    return text


def deterministic_summary(tool_results: Sequence[ToolResult]) -> str:
    if not tool_results:
        return "No tool ran for this request."
    last = tool_results[-1]
    if last.status is ToolStatus.SUCCESS:
        tool = last.tool
        if tool in {ToolName.FIND_BY_INGREDIENTS, ToolName.FIND_BY_DISH}:
            return "Recipe results are shown from the validated search data."
        if tool is ToolName.FIND_RECIPE_WEB:
            return "A validated web recipe candidate is shown."
        if tool is ToolName.GET_RECIPE:
            return "Recipe details are shown from the validated recipe record."
        if tool is ToolName.GET_ESSENTIAL_OPTIONAL:
            return "Saved ingredient labels are shown for this recipe."
        if tool is ToolName.COMPARE_INGREDIENTS:
            return "Ingredient comparison is shown from recipe data."
        if tool is ToolName.SUGGEST_SUBSTITUTE:
            return "Substitute suggestions are shown from the curated list."
        if tool in {ToolName.FIND_ARTICLES, ToolName.FIND_VIDEOS}:
            return "Related links are shown from the web tools."
        return "The tool completed successfully."
    if last.status is ToolStatus.NO_MATCH:
        if last.reason == "PREFERENCE_NO_MATCH":
            return "No local recipe meets the current strict filters."
        if last.reason == "GENUINE_LOCAL_MISS":
            return "No plausible local dish match was found."
        if last.reason == "WEB_NO_RESULTS":
            return "No web recipes were found for that dish."
        if last.reason == "NO_SUBSTITUTION_AVAILABLE":
            return "No substitution is available for that ingredient."
        return "No matching results were found."
    if last.status is ToolStatus.VALIDATION_ERROR:
        return "The request could not be validated."
    if last.status is ToolStatus.UNAUTHORIZED:
        return "The requested recipe or conversation is not available."
    if last.status is ToolStatus.PROVIDER_FAILURE:
        return "The external recipe provider failed. Please try again later."
    if last.status is ToolStatus.STALE:
        return "The results are stale. Please rerun the search."
    return "The requested recipe data is temporarily unavailable."


def failure_summary(status: ToolStatus) -> str:
    if status is ToolStatus.NO_MATCH:
        return "No matching results were found."
    if status is ToolStatus.VALIDATION_ERROR:
        return "The request could not be validated."
    if status is ToolStatus.UNAUTHORIZED:
        return "You are not authorized to access that conversation or selection."
    if status is ToolStatus.PROVIDER_FAILURE:
        return "The recipe provider is temporarily unavailable."
    if status is ToolStatus.STALE:
        return "These results are stale; rerun the search."
    return "The recipe service is temporarily unavailable."


def render_links(tool_results: Sequence[ToolResult]) -> tuple[dict[str, str], ...]:
    """Links come solely from successful tool results, validated and capped."""
    links: list[dict[str, str]] = []
    seen: set[str] = set()
    per_kind: dict[str, int] = {"article": 0, "video": 0}
    for result in tool_results:
        if result.status is not ToolStatus.SUCCESS or not result.data:
            continue
        if result.tool not in {ToolName.FIND_ARTICLES, ToolName.FIND_VIDEOS}:
            continue
        raw_links = result.data.get("links")
        if not isinstance(raw_links, list):
            continue
        for item in raw_links:
            if not isinstance(item, Mapping):
                continue
            title = item.get("title")
            url = item.get("url")
            kind = item.get("kind")
            if (
                not isinstance(title, str)
                or not isinstance(url, str)
                or kind not in per_kind
            ):
                continue
            clean_title = " ".join(title.split())[:200]
            clean_url = url.strip()
            if (
                not clean_title
                or not clean_url.startswith("https://")
                or len(clean_url) > 2048
            ):
                continue
            if clean_url in seen:
                continue
            if per_kind[kind] >= 2:
                continue
            seen.add(clean_url)
            per_kind[kind] += 1
            links.append({"title": clean_title, "url": clean_url, "kind": kind})
    return tuple(links)


__all__ = [
    "FakeLLM",
    "ModelAdapter",
    "decision_to_request",
    "deterministic_summary",
    "failure_summary",
    "parse_intent_proposal",
    "render_links",
    "sanitize_explanation",
]

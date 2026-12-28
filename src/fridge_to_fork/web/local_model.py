"""Deterministic offline model adapter for the local demo chat surface."""

from __future__ import annotations

import json
import re
from typing import Any, Mapping, Sequence

from ..agent_tools.contracts import ToolResult
from ..agent_tools.model import deterministic_summary

_INGREDIENT_PREFIXES = (
    "what can i make with ",
    "what can i cook with ",
    "what can i make using ",
    "recipes with ",
    "recipes using ",
    "recipe with ",
    "recipe using ",
    "find recipes with ",
    "find recipes using ",
    "search recipes with ",
    "i have ",
    "i've got ",
    "i got ",
    "using ",
)
_DISH_PREFIXES = (
    "show me ",
    "find me ",
    "find ",
    "search for ",
    "search ",
    "how to make ",
    "how do i make ",
    "recipe for ",
    "recipes for ",
    "give me ",
    "suggest ",
    "make ",
    "cook ",
)
_INGREDIENT_TAILS = (
    " what can i make",
    " what can i cook",
    " recipes",
    " recipe ideas",
    " ideas",
    " for dinner",
    " for lunch",
)
_DISH_TAILS = (" recipe", " recipes")
_SPLIT_INGREDIENTS = re.compile(r"\s*(?:,|;|\band\b)\s*", re.IGNORECASE)


def _clean(text: str) -> str:
    return " ".join(text.strip().split())


def _strip_prefix(text: str, prefixes: Sequence[str]) -> tuple[str, bool]:
    lowered = text.casefold()
    for prefix in prefixes:
        if lowered.startswith(prefix):
            return text[len(prefix) :].strip(), True
    return text, False


def _normalise_ingredients(text: str) -> str:
    value = text.strip().strip("?.! ")
    lowered = value.casefold()
    for tail in _INGREDIENT_TAILS:
        if lowered.endswith(tail):
            value = value[: len(value) - len(tail)].strip(" ?.!")
            lowered = value.casefold()
    pieces = [part.strip(" ?.!") for part in _SPLIT_INGREDIENTS.split(value)]
    unique: list[str] = []
    seen: set[str] = set()
    for piece in pieces:
        cleaned = _clean(piece)
        if not cleaned or len(cleaned) > 80:
            continue
        key = cleaned.casefold()
        if key in seen:
            continue
        seen.add(key)
        unique.append(cleaned)
        if len(unique) >= 20:
            break
    return ", ".join(unique)[:1000]


def _normalise_dish(text: str) -> str:
    value = text.strip().strip("?.! ")
    lowered = value.casefold()
    for tail in _DISH_TAILS:
        if lowered.endswith(tail):
            value = value[: len(value) - len(tail)].strip(" ?.!")
            lowered = value.casefold()
    return _clean(value)[:160]


class LocalIntentModel:
    """Small rules-based stand-in for a chat model; never fabricates results."""

    def interpret_intent(
        self, *, context: Sequence[Mapping[str, str]], user_text: str
    ) -> Any:
        text = _clean(user_text)
        if not text:
            return {
                "clarification": True,
                "clarification_question": "Tell me what you would like to cook.",
            }
        lowered = text.casefold()
        if lowered.startswith(("ingredients:", "i have", "i've got")):
            remainder = lowered.split(":", 1)[1] if ":" in lowered else None
            source = text.split(":", 1)[1] if remainder is not None else text
            source, _ = _strip_prefix(source, _INGREDIENT_PREFIXES)
            ingredients = _normalise_ingredients(source)
            if ingredients:
                return {"path": "ingredients", "ingredients_text": ingredients}
        if " with " in lowered and any(
            lowered.startswith(prefix)
            for prefix in ("what can i make", "what can i cook", "recipes", "find recipes")
        ):
            source = text[lowered.index(" with ") + len(" with ") :]
            ingredients = _normalise_ingredients(source)
            if ingredients:
                return {"path": "ingredients", "ingredients_text": ingredients}
        stripped, matched_ingredient = _strip_prefix(text, _INGREDIENT_PREFIXES)
        if matched_ingredient:
            ingredients = _normalise_ingredients(stripped)
            if ingredients:
                return {"path": "ingredients", "ingredients_text": ingredients}
        dish_source, _ = _strip_prefix(text, _DISH_PREFIXES)
        dish = _normalise_dish(dish_source)
        if dish:
            return {"path": "recipe_name", "recipe_name": dish}
        return {
            "clarification": True,
            "clarification_question": "Could you tell me a dish or some ingredients?",
        }

    def phrase_explanation(
        self,
        *,
        context: Sequence[Mapping[str, str]],
        tool_results: Sequence[ToolResult],
    ) -> str:
        return deterministic_summary(tool_results)

"""F9-D04 and F9-D05 structural validation and confidence routing."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from ..ingredient_search.contracts import IngredientRole, RoleReviewStatus
from .contracts import (
    APPROVED_THRESHOLD,
    PENDING_THRESHOLD,
    ClassifierInput,
    DraftIngredientLabel,
    EvaluatedIngredientLabel,
    normalize_for_cache,
)


@dataclass(frozen=True)
class OutputEvaluation:
    structurally_valid: bool
    labels: tuple[EvaluatedIngredientLabel, ...]
    error_reason: str | None = None


def route_confidence(confidence: float) -> RoleReviewStatus:
    if confidence >= APPROVED_THRESHOLD:
        return RoleReviewStatus.APPROVED
    if confidence >= PENDING_THRESHOLD:
        return RoleReviewStatus.PENDING_REVIEW
    return RoleReviewStatus.REJECTED


def evaluate_classifier_output(
    recipe_input: ClassifierInput,
    raw_items: Sequence[DraftIngredientLabel | Mapping[str, Any]] | Any,
) -> OutputEvaluation:
    expected_by_key: dict[str, str] = {}
    for item in recipe_input.canonical_ingredients:
        key = normalize_for_cache(item)
        if key and key not in expected_by_key:
            expected_by_key[key] = item

    if not isinstance(raw_items, Sequence) or isinstance(raw_items, (str, bytes)):
        return _rejected_evaluation(expected_by_key, "output must be a sequence")

    if len(raw_items) != len(expected_by_key):
        return _rejected_evaluation(
            expected_by_key,
            f"expected {len(expected_by_key)} labels, received {len(raw_items)}",
        )

    seen_keys: set[str] = set()
    parsed_by_key: dict[str, EvaluatedIngredientLabel] = {}
    for entry in raw_items:
        if isinstance(entry, DraftIngredientLabel):
            raw_name = entry.canonical_name
            raw_role: Any = entry.role.value
            raw_conf: Any = entry.confidence
        elif isinstance(entry, Mapping):
            raw_name = entry.get("canonical_name")
            raw_role = entry.get("role")
            raw_conf = entry.get("confidence")
        else:
            return _rejected_evaluation(expected_by_key, "entry must be a mapping")

        if not isinstance(raw_name, str) or not raw_name.strip():
            return _rejected_evaluation(expected_by_key, "blank ingredient name")

        key = normalize_for_cache(raw_name)
        if key not in expected_by_key:
            return _rejected_evaluation(
                expected_by_key, f"unexpected ingredient '{raw_name}'"
            )
        if key in seen_keys:
            return _rejected_evaluation(
                expected_by_key, f"duplicate ingredient '{raw_name}'"
            )

        if isinstance(raw_role, IngredientRole):
            role = raw_role
        elif isinstance(raw_role, str) and raw_role in {
            IngredientRole.ESSENTIAL.value,
            IngredientRole.OPTIONAL.value,
        }:
            role = IngredientRole(raw_role)
        else:
            return _rejected_evaluation(expected_by_key, "invalid role enum")

        if (
            isinstance(raw_conf, bool)
            or not isinstance(raw_conf, (int, float))
            or not math.isfinite(float(raw_conf))
            or float(raw_conf) < 0.0
            or float(raw_conf) > 1.0
        ):
            return _rejected_evaluation(expected_by_key, "confidence out of [0, 1]")

        confidence = float(raw_conf)
        seen_keys.add(key)
        parsed_by_key[key] = EvaluatedIngredientLabel(
            canonical_name=expected_by_key[key],
            role=role,
            confidence=confidence,
            review_status=route_confidence(confidence),
        )

    ordered = tuple(parsed_by_key[key] for key in expected_by_key)
    return OutputEvaluation(structurally_valid=True, labels=ordered)


def _rejected_evaluation(
    expected_by_key: Mapping[str, str], reason: str
) -> OutputEvaluation:
    return OutputEvaluation(
        structurally_valid=False,
        error_reason=reason,
        labels=tuple(
            EvaluatedIngredientLabel(
                canonical_name=canonical,
                role=None,
                confidence=None,
                review_status=RoleReviewStatus.REJECTED,
                reason=reason,
            )
            for canonical in expected_by_key.values()
        ),
    )

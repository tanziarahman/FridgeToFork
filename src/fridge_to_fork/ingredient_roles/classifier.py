"""Classifier port, deterministic fake, and data-prep live config validator."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Mapping, Protocol, Sequence
from urllib.parse import urlparse

from ..ingredient_search.contracts import IngredientRole
from .contracts import ClassifierInput, DraftIngredientLabel

_DEFAULT_OPTIONAL_TERMS = frozenset(
    {
        "coriander",
        "coriander leaves",
        "cilantro",
        "parsley",
        "mint",
        "mint leaves",
        "water",
        "salt",
        "black pepper",
        "garnish",
        "sesame seeds",
    }
)


class ClassifierProviderError(RuntimeError):
    """Raised when the offline classifier provider fails or times out."""


class LiveClassifierConfigurationError(RuntimeError):
    """Raised when live data-prep classifier settings are missing or invalid."""


class RoleClassifierPort(Protocol):
    def classify_recipe(
        self, recipe_input: ClassifierInput
    ) -> Sequence[DraftIngredientLabel | Mapping[str, Any]]:
        """Draft one role label per canonical ingredient for offline data-prep."""


@dataclass(frozen=True)
class LiveClassifierConfig:
    api_key: str
    model_name: str
    prompt_version: str
    endpoint_url: str = "https://generativelanguage.googleapis.com/v1beta"
    timeout_seconds: float = 15.0


def validate_live_classifier_config(
    config: LiveClassifierConfig,
) -> LiveClassifierConfig:
    problems: list[str] = []
    if not config.api_key or not config.api_key.strip():
        problems.append("CLASSIFIER_API_KEY is required")
    if not config.model_name or not config.model_name.strip():
        problems.append("CLASSIFIER_MODEL_NAME is required")
    if not config.prompt_version or not config.prompt_version.strip():
        problems.append("CLASSIFIER_PROMPT_VERSION is required")
    parsed = urlparse(config.endpoint_url)
    if parsed.scheme != "https" or not parsed.hostname:
        problems.append("CLASSIFIER_ENDPOINT_URL must be an https URL")
    if config.timeout_seconds <= 0 or config.timeout_seconds > 60:
        problems.append("CLASSIFIER_TIMEOUT_SECONDS must be between 0 and 60")
    if problems:
        raise LiveClassifierConfigurationError(
            "Invalid live classifier configuration: " + "; ".join(problems)
        )
    return config


class FakeRoleClassifier:
    """Deterministic fake classifier for tests and offline demo runs."""

    def __init__(
        self,
        *,
        custom_outputs: Mapping[str, Sequence[DraftIngredientLabel]] | None = None,
        scripted_raw_responses: Mapping[str, list[Any]] | None = None,
        fail_on_srnos: set[str] | None = None,
        default_confidence: float = 0.93,
    ) -> None:
        self._custom_outputs = dict(custom_outputs or {})
        self._scripted_raw = {
            key: list(values)
            for key, values in (scripted_raw_responses or {}).items()
        }
        self._fail_on_srnos = set(fail_on_srnos or set())
        self._default_confidence = default_confidence
        self.call_count = 0
        self.inputs_seen: list[ClassifierInput] = []

    def classify_recipe(
        self, recipe_input: ClassifierInput
    ) -> Sequence[DraftIngredientLabel | Mapping[str, Any]]:
        self.call_count += 1
        self.inputs_seen.append(recipe_input)

        if recipe_input.source_srno in self._fail_on_srnos:
            raise ClassifierProviderError(
                f"simulated classifier outage on recipe {recipe_input.source_srno}"
            )

        scripted = self._scripted_raw.get(recipe_input.source_srno)
        if scripted:
            return scripted.pop(0)

        if recipe_input.source_srno in self._custom_outputs:
            return self._custom_outputs[recipe_input.source_srno]

        seen: set[str] = set()
        labels: list[DraftIngredientLabel] = []
        unique_ingredients = []
        for name in recipe_input.canonical_ingredients:
            key = " ".join(name.strip().casefold().split())
            if key and key not in seen:
                seen.add(key)
                unique_ingredients.append(name)

        for idx, name in enumerate(unique_ingredients):
            normalized = " ".join(name.strip().casefold().split())
            is_optional = (
                normalized in _DEFAULT_OPTIONAL_TERMS and len(unique_ingredients) > 1
            )
            if idx == 0 and all(
                " ".join(item.strip().casefold().split()) in _DEFAULT_OPTIONAL_TERMS
                for item in unique_ingredients
            ):
                is_optional = False
            labels.append(
                DraftIngredientLabel(
                    canonical_name=name,
                    role=(
                        IngredientRole.OPTIONAL
                        if is_optional
                        else IngredientRole.ESSENTIAL
                    ),
                    confidence=self._default_confidence,
                )
            )
        return tuple(labels)


class LiveHttpRoleClassifier:
    """Data-prep-only HTTPS JSON classifier adapter (never used in request paths)."""

    def __init__(self, config: LiveClassifierConfig) -> None:
        self._config = validate_live_classifier_config(config)

    def classify_recipe(
        self, recipe_input: ClassifierInput
    ) -> Sequence[Mapping[str, Any]]:
        payload = json.dumps(
            {
                "model": self._config.model_name,
                "prompt_version": self._config.prompt_version,
                "dish_name": recipe_input.dish_name,
                "ingredients": list(recipe_input.canonical_ingredients),
            }
        ).encode("utf-8")
        request = urllib.request.Request(
            self._config.endpoint_url,
            data=payload,
            method="POST",
            headers={
                "Authorization": f"Bearer {self._config.api_key}",
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(
                request, timeout=self._config.timeout_seconds
            ) as response:
                body = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            raise ClassifierProviderError("live classifier call failed") from None
        items = body.get("labels") if isinstance(body, Mapping) else None
        if not isinstance(items, list):
            return []
        return items

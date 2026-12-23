"""Map catalogue and match results to user-actionable ingredient-search states."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from .contracts import CatalogReason, CatalogResponse, CatalogStatus
from .matching import (
    CandidateDisplayGroup,
    RankedIngredientCandidate,
    rank_candidates,
)


class IngredientSearchAction(StrEnum):
    CORRECT_INGREDIENTS = "CORRECT_INGREDIENTS"
    SHOW_RESULTS = "SHOW_RESULTS"
    SHOW_OTHER_POSSIBILITIES = "SHOW_OTHER_POSSIBILITIES"
    OFFER_CUISINE_BROADENING = "OFFER_CUISINE_BROADENING"
    ASK_TO_RELAX_PREFERENCE = "ASK_TO_RELAX_PREFERENCE"
    SHOW_NO_MATCH = "SHOW_NO_MATCH"
    SHOW_UNAVAILABLE = "SHOW_UNAVAILABLE"
    REFRESH_CATALOGUE = "REFRESH_CATALOGUE"
    REQUIRE_SIGN_IN = "REQUIRE_SIGN_IN"


class IngredientSearchOutcome(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    action: IngredientSearchAction
    response: CatalogResponse
    candidates: tuple[RankedIngredientCandidate, ...] = ()


def resolve_ingredient_search(
    response: CatalogResponse,
) -> IngredientSearchOutcome:
    """Keep correction, no-match, stale, and unavailable states distinct."""
    if response.status is CatalogStatus.VALIDATION_ERROR:
        return _outcome(IngredientSearchAction.CORRECT_INGREDIENTS, response)
    if response.status is CatalogStatus.UNAUTHORIZED:
        return _outcome(IngredientSearchAction.REQUIRE_SIGN_IN, response)
    if response.status is CatalogStatus.UNAVAILABLE:
        return _outcome(IngredientSearchAction.SHOW_UNAVAILABLE, response)
    if response.status is CatalogStatus.STALE:
        return _outcome(IngredientSearchAction.REFRESH_CATALOGUE, response)
    if response.status is CatalogStatus.NO_MATCH:
        return _outcome(_no_match_action(response.reason), response)
    if not response.recognized_ingredients:
        return _outcome(IngredientSearchAction.CORRECT_INGREDIENTS, response)

    candidates = rank_candidates(response)
    if any(
        candidate.display_group is CandidateDisplayGroup.RELIABLE
        for candidate in candidates
    ):
        return _outcome(IngredientSearchAction.SHOW_RESULTS, response, candidates)
    if candidates:
        return _outcome(
            IngredientSearchAction.SHOW_OTHER_POSSIBILITIES, response, candidates
        )
    return _outcome(IngredientSearchAction.SHOW_NO_MATCH, response)


def _no_match_action(reason: CatalogReason | None) -> IngredientSearchAction:
    if reason is CatalogReason.CUISINE_NO_MATCH:
        return IngredientSearchAction.OFFER_CUISINE_BROADENING
    if reason is CatalogReason.PREFERENCE_NO_MATCH:
        return IngredientSearchAction.ASK_TO_RELAX_PREFERENCE
    return IngredientSearchAction.SHOW_NO_MATCH


def _outcome(
    action: IngredientSearchAction,
    response: CatalogResponse,
    candidates: tuple[RankedIngredientCandidate, ...] = (),
) -> IngredientSearchOutcome:
    return IngredientSearchOutcome(
        action=action,
        response=response,
        candidates=candidates,
    )

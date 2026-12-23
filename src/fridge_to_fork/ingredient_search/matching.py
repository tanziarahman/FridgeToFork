"""Deterministic ingredient-fit comparison and ranking for Feature 4."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from .contracts import (
    CatalogCandidate,
    CatalogResponse,
    CatalogStatus,
    IngredientRole,
    RoleReviewStatus,
)


class IngredientMatchStatus(StrEnum):
    FULL = "FULL"
    PARTIAL = "PARTIAL"
    UNCERTAIN_ROLE = "UNCERTAIN_ROLE"


class CandidateDisplayGroup(StrEnum):
    RELIABLE = "RELIABLE"
    OTHER_POSSIBILITIES = "OTHER_POSSIBILITIES"


class RankedIngredientCandidate(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    candidate: CatalogCandidate
    match_status: IngredientMatchStatus
    display_group: CandidateDisplayGroup
    matched_user_ingredients: tuple[str, ...]
    missing_essential_ingredients: tuple[str, ...]
    rank: int = Field(ge=1)


def rank_candidates(
    catalog_response: CatalogResponse,
) -> tuple[RankedIngredientCandidate, ...]:
    """Compare eligible catalogue candidates with recognized user ingredients."""
    if catalog_response.status is not CatalogStatus.SUCCESS:
        raise ValueError("ingredient matching requires a successful catalogue response")

    recognized_by_key = {
        ingredient.canonical_name.casefold(): ingredient.canonical_name
        for ingredient in catalog_response.recognized_ingredients
    }
    matches = [
        match
        for candidate in catalog_response.candidates
        if (
            match := _compare_candidate(candidate, recognized_by_key)
        )
        is not None
    ]
    ordered = sorted(matches, key=_ranking_key)
    return tuple(
        match.model_copy(update={"rank": rank})
        for rank, match in enumerate(ordered, start=1)
    )


def _compare_candidate(
    candidate: CatalogCandidate,
    recognized_by_key: dict[str, str],
) -> RankedIngredientCandidate | None:
    roles = candidate.ingredient_roles
    if not roles:
        return None

    role_names = {role.canonical_ingredient.casefold() for role in roles}
    matched = tuple(
        sorted(
            (
                canonical_name
                for key, canonical_name in recognized_by_key.items()
                if key in role_names
            ),
            key=str.casefold,
        )
    )
    if not matched:
        return None

    if any(
        role.review_status is not RoleReviewStatus.APPROVED or role.role is None
        for role in roles
    ):
        return RankedIngredientCandidate(
            candidate=candidate,
            match_status=IngredientMatchStatus.UNCERTAIN_ROLE,
            display_group=CandidateDisplayGroup.OTHER_POSSIBILITIES,
            matched_user_ingredients=matched,
            missing_essential_ingredients=(),
            rank=1,
        )

    essential_names = {
        role.canonical_ingredient
        for role in roles
        if role.role is IngredientRole.ESSENTIAL
    }
    if not essential_names:
        return None

    recognized_keys = set(recognized_by_key)
    missing = tuple(
        sorted(
            (
                name
                for name in essential_names
                if name.casefold() not in recognized_keys
            ),
            key=str.casefold,
        )
    )
    if not missing:
        return RankedIngredientCandidate(
            candidate=candidate,
            match_status=IngredientMatchStatus.FULL,
            display_group=CandidateDisplayGroup.RELIABLE,
            matched_user_ingredients=matched,
            missing_essential_ingredients=(),
            rank=1,
        )

    essential_keys = {name.casefold() for name in essential_names}
    matched_essential = essential_keys & recognized_keys
    if not matched_essential:
        return None

    return RankedIngredientCandidate(
        candidate=candidate,
        match_status=IngredientMatchStatus.PARTIAL,
        display_group=CandidateDisplayGroup.RELIABLE,
        matched_user_ingredients=matched,
        missing_essential_ingredients=missing,
        rank=1,
    )


def _ranking_key(
    match: RankedIngredientCandidate,
) -> tuple[int, int, int, str]:
    source_id = match.candidate.source_srno
    if match.match_status is IngredientMatchStatus.FULL:
        return (0, 0, 0, source_id)
    if match.match_status is IngredientMatchStatus.PARTIAL:
        return (
            1,
            len(match.missing_essential_ingredients),
            -len(match.matched_user_ingredients),
            source_id,
        )
    return (2, 0, -len(match.matched_user_ingredients), source_id)

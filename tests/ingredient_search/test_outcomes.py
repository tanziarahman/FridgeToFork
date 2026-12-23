import pytest

from fridge_to_fork.ingredient_search.contracts import (
    CatalogCandidate,
    CatalogReason,
    CatalogResponse,
    CatalogStatus,
    IngredientResolution,
    IngredientRole,
    PreferenceEvidence,
    PreferenceKey,
    PreferenceMatch,
    PreferenceValueStatus,
    RoleAssignment,
    RoleReviewStatus,
)
from fridge_to_fork.ingredient_search.matching import (
    CandidateDisplayGroup,
    IngredientMatchStatus,
)
from fridge_to_fork.ingredient_search.outcomes import (
    IngredientSearchAction,
    resolve_ingredient_search,
)


def make_catalog_response(
    *,
    status: CatalogStatus = CatalogStatus.SUCCESS,
    reason: CatalogReason | None = None,
    recognized: tuple[str, ...] = ("tomato",),
    unrecognized: tuple[str, ...] = (),
    candidates: tuple[CatalogCandidate, ...] = (),
) -> CatalogResponse:
    return CatalogResponse(
        status=status,
        reason=reason,
        snapshot_version="catalog-2026-12",
        recognized_ingredients=tuple(
            IngredientResolution(
                raw_name=name,
                canonical_name=name,
                provenance="fixture-alias",
            )
            for name in recognized
        ),
        unrecognized_ingredients=unrecognized,
        candidates=candidates,
    )


def make_candidate(
    *,
    role_status: RoleReviewStatus = RoleReviewStatus.APPROVED,
) -> CatalogCandidate:
    return CatalogCandidate(
        recipe_id="recipe-1",
        source_srno="1",
        recipe_name="Tomato Soup",
        snapshot_version="catalog-2026-12",
        ingredient_roles=(
            RoleAssignment(
                canonical_ingredient="tomato",
                role=IngredientRole.ESSENTIAL,
                review_status=role_status,
                confidence=0.95 if role_status is RoleReviewStatus.APPROVED else 0.7,
                provenance="fixture-role",
            ),
        ),
        preference_evidence=(
            PreferenceEvidence(
                preference=PreferenceKey.DIET,
                match=PreferenceMatch.MATCH,
                value_status=PreferenceValueStatus.KNOWN,
                provenance="fixture-preference",
            ),
        ),
        provenance=("fixture-snapshot",),
    )


def test_no_recognized_ingredients_requests_correction_not_no_match() -> None:
    response = make_catalog_response(
        recognized=(),
        unrecognized=("mystery root",),
    )

    outcome = resolve_ingredient_search(response)

    assert outcome.action is IngredientSearchAction.CORRECT_INGREDIENTS
    assert outcome.response.unrecognized_ingredients == ("mystery root",)
    assert outcome.candidates == ()


def test_mixed_input_searches_recognized_terms_and_keeps_unknown_terms() -> None:
    response = make_catalog_response(
        recognized=("tomato",),
        unrecognized=("mystery root",),
        candidates=(make_candidate(),),
    )

    outcome = resolve_ingredient_search(response)

    assert outcome.action is IngredientSearchAction.SHOW_RESULTS
    assert outcome.response.unrecognized_ingredients == ("mystery root",)
    assert len(outcome.candidates) == 1
    assert outcome.candidates[0].match_status is IngredientMatchStatus.FULL


@pytest.mark.parametrize(
    ("reason", "expected_action"),
    [
        (CatalogReason.CUISINE_NO_MATCH, IngredientSearchAction.OFFER_CUISINE_BROADENING),
        (CatalogReason.PREFERENCE_NO_MATCH, IngredientSearchAction.ASK_TO_RELAX_PREFERENCE),
        (CatalogReason.NO_CANDIDATES, IngredientSearchAction.SHOW_NO_MATCH),
    ],
)
def test_no_match_reason_maps_to_the_correct_user_action(
    reason: CatalogReason,
    expected_action: IngredientSearchAction,
) -> None:
    response = make_catalog_response(
        status=CatalogStatus.NO_MATCH,
        reason=reason,
    )

    outcome = resolve_ingredient_search(response)

    assert outcome.action is expected_action
    assert outcome.response.reason is reason


def test_unavailable_catalogue_is_not_presented_as_no_match() -> None:
    response = make_catalog_response(
        status=CatalogStatus.UNAVAILABLE,
        reason=CatalogReason.CATALOGUE_UNAVAILABLE,
    )

    outcome = resolve_ingredient_search(response)

    assert outcome.action is IngredientSearchAction.SHOW_UNAVAILABLE
    assert outcome.response.status is CatalogStatus.UNAVAILABLE


def test_stale_cuisine_requests_refresh_without_changing_user_input() -> None:
    response = make_catalog_response(
        status=CatalogStatus.STALE,
        reason=CatalogReason.STALE_CUISINE,
    )

    outcome = resolve_ingredient_search(response)

    assert outcome.action is IngredientSearchAction.REFRESH_CATALOGUE
    assert outcome.response.reason is CatalogReason.STALE_CUISINE


def test_uncertain_candidates_are_exposed_as_other_possibilities() -> None:
    response = make_catalog_response(
        candidates=(
            make_candidate(role_status=RoleReviewStatus.PENDING_REVIEW),
        )
    )

    outcome = resolve_ingredient_search(response)

    assert outcome.action is IngredientSearchAction.SHOW_OTHER_POSSIBILITIES
    assert len(outcome.candidates) == 1
    assert outcome.candidates[0].match_status is IngredientMatchStatus.UNCERTAIN_ROLE
    assert outcome.candidates[0].display_group is CandidateDisplayGroup.OTHER_POSSIBILITIES


def test_success_without_reliable_or_uncertain_matches_is_no_match() -> None:
    response = make_catalog_response(
        candidates=(
            CatalogCandidate(
                recipe_id="recipe-2",
                source_srno="2",
                recipe_name="Rice",
                snapshot_version="catalog-2026-12",
                ingredient_roles=(
                    RoleAssignment(
                        canonical_ingredient="rice",
                        role=IngredientRole.ESSENTIAL,
                        review_status=RoleReviewStatus.APPROVED,
                        confidence=0.99,
                        provenance="fixture-role",
                    ),
                ),
                preference_evidence=(),
                provenance=("fixture-snapshot",),
            ),
        )
    )

    outcome = resolve_ingredient_search(response)

    assert outcome.action is IngredientSearchAction.SHOW_NO_MATCH
    assert outcome.candidates == ()

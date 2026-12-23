import pytest

from fridge_to_fork.ingredient_search.contracts import (
    CatalogCandidate,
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
    rank_candidates,
)


def make_role(
    name: str,
    role: IngredientRole,
    review_status: RoleReviewStatus = RoleReviewStatus.APPROVED,
) -> RoleAssignment:
    return RoleAssignment(
        canonical_ingredient=name,
        role=role,
        review_status=review_status,
        confidence=0.98 if review_status is RoleReviewStatus.APPROVED else 0.7,
        provenance="fixture-role",
    )


def make_candidate(
    source_srno: str,
    roles: tuple[RoleAssignment, ...],
) -> CatalogCandidate:
    return CatalogCandidate(
        recipe_id=f"recipe-{source_srno}",
        source_srno=source_srno,
        recipe_name=f"Recipe {source_srno}",
        snapshot_version="catalog-2026-12",
        ingredient_roles=roles,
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


def make_response(
    candidates: tuple[CatalogCandidate, ...],
    recognized_names: tuple[str, ...],
) -> CatalogResponse:
    return CatalogResponse(
        status=CatalogStatus.SUCCESS,
        snapshot_version="catalog-2026-12",
        recognized_ingredients=tuple(
            IngredientResolution(
                raw_name=name,
                canonical_name=name,
                provenance="fixture-alias",
            )
            for name in recognized_names
        ),
        candidates=candidates,
    )


def test_full_matches_rank_before_partial_matches() -> None:
    full = make_candidate(
        "10",
        (
            make_role("tomato", IngredientRole.ESSENTIAL),
            make_role("onion", IngredientRole.ESSENTIAL),
        ),
    )
    partial = make_candidate(
        "20",
        (
            make_role("tomato", IngredientRole.ESSENTIAL),
            make_role("onion", IngredientRole.ESSENTIAL),
            make_role("garlic", IngredientRole.ESSENTIAL),
        ),
    )

    ranked = rank_candidates(make_response((partial, full), ("tomato", "onion")))

    assert [item.candidate.source_srno for item in ranked] == ["10", "20"]
    assert [item.match_status for item in ranked] == [
        IngredientMatchStatus.FULL,
        IngredientMatchStatus.PARTIAL,
    ]


def test_partial_matches_rank_by_missing_then_user_ingredients_matched() -> None:
    fewer_missing_more_matched = make_candidate(
        "20",
        (
            make_role("tomato", IngredientRole.ESSENTIAL),
            make_role("onion", IngredientRole.ESSENTIAL),
            make_role("garlic", IngredientRole.ESSENTIAL),
            make_role("basil", IngredientRole.OPTIONAL),
            make_role("cumin", IngredientRole.OPTIONAL),
        ),
    )
    fewer_missing_fewer_matched = make_candidate(
        "10",
        (
            make_role("tomato", IngredientRole.ESSENTIAL),
            make_role("onion", IngredientRole.ESSENTIAL),
            make_role("ginger", IngredientRole.ESSENTIAL),
            make_role("basil", IngredientRole.OPTIONAL),
        ),
    )
    more_missing_more_matched = make_candidate(
        "05",
        (
            make_role("tomato", IngredientRole.ESSENTIAL),
            make_role("onion", IngredientRole.ESSENTIAL),
            make_role("garlic", IngredientRole.ESSENTIAL),
            make_role("ginger", IngredientRole.ESSENTIAL),
            make_role("basil", IngredientRole.OPTIONAL),
            make_role("cumin", IngredientRole.OPTIONAL),
        ),
    )

    ranked = rank_candidates(
        make_response(
            (
                more_missing_more_matched,
                fewer_missing_fewer_matched,
                fewer_missing_more_matched,
            ),
            ("tomato", "onion", "basil", "cumin"),
        )
    )

    assert [item.candidate.source_srno for item in ranked] == ["20", "10", "05"]
    assert ranked[0].missing_essential_ingredients == ("garlic",)
    assert ranked[2].missing_essential_ingredients == ("garlic", "ginger")


def test_optional_ingredients_are_neither_required_nor_missing() -> None:
    candidate = make_candidate(
        "10",
        (
            make_role("tomato", IngredientRole.ESSENTIAL),
            make_role("onion", IngredientRole.ESSENTIAL),
            make_role("basil", IngredientRole.OPTIONAL),
        ),
    )

    ranked = rank_candidates(make_response((candidate,), ("tomato", "basil")))

    assert len(ranked) == 1
    assert ranked[0].match_status is IngredientMatchStatus.PARTIAL
    assert ranked[0].missing_essential_ingredients == ("onion",)
    assert ranked[0].matched_user_ingredients == ("basil", "tomato")


def test_partial_match_handles_canonical_name_case_consistently() -> None:
    candidate = make_candidate(
        "10",
        (
            make_role("tomato", IngredientRole.ESSENTIAL),
            make_role("onion", IngredientRole.ESSENTIAL),
        ),
    )

    ranked = rank_candidates(make_response((candidate,), ("TOMATO",)))

    assert len(ranked) == 1
    assert ranked[0].match_status is IngredientMatchStatus.PARTIAL
    assert ranked[0].missing_essential_ingredients == ("onion",)


def test_uncertain_role_candidate_is_separate_from_confirmed_matches() -> None:
    uncertain = make_candidate(
        "30",
        (
            make_role(
                "tomato",
                IngredientRole.ESSENTIAL,
                RoleReviewStatus.PENDING_REVIEW,
            ),
        ),
    )

    ranked = rank_candidates(make_response((uncertain,), ("tomato",)))

    assert len(ranked) == 1
    assert ranked[0].match_status is IngredientMatchStatus.UNCERTAIN_ROLE
    assert ranked[0].display_group is CandidateDisplayGroup.OTHER_POSSIBILITIES
    assert ranked[0].missing_essential_ingredients == ()


def test_optional_only_overlap_is_not_a_confirmed_match() -> None:
    candidate = make_candidate(
        "40",
        (
            make_role("rice", IngredientRole.ESSENTIAL),
            make_role("coriander", IngredientRole.OPTIONAL),
        ),
    )

    ranked = rank_candidates(make_response((candidate,), ("coriander",)))

    assert ranked == ()


def test_recipe_with_no_essential_roles_is_not_called_uncertain() -> None:
    candidate = make_candidate(
        "41",
        (make_role("coriander", IngredientRole.OPTIONAL),),
    )

    ranked = rank_candidates(make_response((candidate,), ("coriander",)))

    assert ranked == ()


def test_equal_ingredient_fit_uses_source_identity_as_stable_tie_break() -> None:
    later_source_id = make_candidate(
        "20",
        (make_role("tomato", IngredientRole.ESSENTIAL),),
    )
    earlier_source_id = make_candidate(
        "10",
        (make_role("tomato", IngredientRole.ESSENTIAL),),
    )

    ranked = rank_candidates(
        make_response((later_source_id, earlier_source_id), ("tomato",))
    )

    assert [item.candidate.source_srno for item in ranked] == ["10", "20"]
    assert [item.rank for item in ranked] == [1, 2]


def test_matching_requires_successful_catalog_response() -> None:
    unavailable = CatalogResponse(
        status=CatalogStatus.UNAVAILABLE,
        reason="CATALOGUE_UNAVAILABLE",
    )

    with pytest.raises(ValueError, match="successful catalogue response"):
        rank_candidates(unavailable)

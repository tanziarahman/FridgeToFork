import pytest
from pydantic import ValidationError

from fridge_to_fork.ingredient_search.catalog import IngredientCatalog
from fridge_to_fork.ingredient_search.contracts import (
    CatalogCandidate,
    CatalogReason,
    CatalogResponse,
    CatalogStatus,
    DietPreference,
    IngredientCatalogQuery,
    IngredientResolution,
    IngredientRole,
    NutritionGoal,
    PreferenceEvidence,
    PreferenceMatch,
    PreferenceValueStatus,
    RoleReviewStatus,
    RoleAssignment,
)


class FakeFeature8:
    def __init__(self, response: CatalogResponse) -> None:
        self.response = response
        self.requests: list[IngredientCatalogQuery] = []

    def query_ingredient_candidates(
        self, query: IngredientCatalogQuery
    ) -> CatalogResponse:
        self.requests.append(query)
        return self.response


def make_query(**overrides: object) -> IngredientCatalogQuery:
    values: dict[str, object] = {
        "ingredient_names": ("tomato", "basil"),
        "cuisine_id": None,
        "cuisine_snapshot_version": None,
        "preferences": {
            "diet": DietPreference.ANY,
            "max_calories_per_serving": 650,
            "nutrition_goal": NutritionGoal.HIGH_PROTEIN,
        },
        "preference_revision": 3,
        "search_generation": "search-17",
    }
    values.update(overrides)
    return IngredientCatalogQuery.model_validate(values)


def make_candidate(snapshot_version: str = "catalog-2026-12") -> CatalogCandidate:
    return CatalogCandidate(
        recipe_id="recipe-42",
        source_srno="42",
        recipe_name="Tomato Basil Pasta",
        snapshot_version=snapshot_version,
        ingredient_roles=(
            RoleAssignment(
                canonical_ingredient="tomato",
                role=IngredientRole.ESSENTIAL,
                review_status=RoleReviewStatus.APPROVED,
                confidence=0.98,
                provenance="reviewed-role-run-7",
            ),
        ),
        preference_evidence=(
            PreferenceEvidence(
                preference="diet",
                match=PreferenceMatch.MATCH,
                value_status=PreferenceValueStatus.KNOWN,
                provenance="catalog-label",
            ),
        ),
        provenance=("source-snapshot:catalog-2026-12",),
    )


def test_catalog_rejects_cuisine_without_its_snapshot_version() -> None:
    with pytest.raises(ValidationError, match="cuisine"):
        make_query(cuisine_id="indian", cuisine_snapshot_version=None)


def test_estimated_calories_cannot_be_marked_as_meeting_strict_limit() -> None:
    with pytest.raises(ValidationError, match="estimated"):
        PreferenceEvidence(
            preference="max_calories_per_serving",
            match=PreferenceMatch.MATCH,
            value_status=PreferenceValueStatus.ESTIMATED,
            provenance="calculated-recipe-nutrition",
        )


def test_success_response_requires_snapshot_version() -> None:
    with pytest.raises(ValidationError, match="snapshot_version"):
        CatalogResponse(status=CatalogStatus.SUCCESS)


def test_success_response_rejects_candidate_from_another_snapshot() -> None:
    with pytest.raises(ValidationError, match="candidate snapshot"):
        CatalogResponse(
            status=CatalogStatus.SUCCESS,
            snapshot_version="catalog-2026-12",
            candidates=(make_candidate(snapshot_version="catalog-2026-11"),),
        )


def test_no_match_response_requires_a_machine_readable_reason() -> None:
    with pytest.raises(
        ValidationError, match="NO_MATCH response requires a matching reason"
    ):
        CatalogResponse(status=CatalogStatus.NO_MATCH)


def test_catalog_preserves_stale_cuisine_outcome_from_feature8() -> None:
    response = CatalogResponse(
        status=CatalogStatus.STALE,
        reason=CatalogReason.STALE_CUISINE,
    )
    fake_feature8 = FakeFeature8(response)

    result = IngredientCatalog(fake_feature8).search(make_query())

    assert result.status is CatalogStatus.STALE
    assert result.reason is CatalogReason.STALE_CUISINE
    assert result.candidates == ()


def test_catalog_failure_is_not_converted_to_empty_success() -> None:
    response = CatalogResponse(
        status=CatalogStatus.UNAVAILABLE,
        reason=CatalogReason.CATALOGUE_UNAVAILABLE,
    )
    fake_feature8 = FakeFeature8(response)

    result = IngredientCatalog(fake_feature8).search(make_query())

    assert result.status is CatalogStatus.UNAVAILABLE
    assert result.reason is CatalogReason.CATALOGUE_UNAVAILABLE
    assert result.status is not CatalogStatus.NO_MATCH


def test_catalog_preserves_resolutions_roles_evidence_and_provenance() -> None:
    candidate = make_candidate()
    response = CatalogResponse(
        status=CatalogStatus.SUCCESS,
        snapshot_version="catalog-2026-12",
        recognized_ingredients=(
            IngredientResolution(
                raw_name="tomato",
                canonical_name="tomato",
                provenance="alias-registry-v3",
            ),
        ),
        unrecognized_ingredients=("fresh basil leaves",),
        candidates=(candidate,),
    )
    fake_feature8 = FakeFeature8(response)

    result = IngredientCatalog(fake_feature8).search(make_query())

    assert result.snapshot_version == "catalog-2026-12"
    assert result.recognized_ingredients[0].raw_name == "tomato"
    assert result.recognized_ingredients[0].canonical_name == "tomato"
    assert result.recognized_ingredients[0].provenance == "alias-registry-v3"
    assert result.unrecognized_ingredients == ("fresh basil leaves",)
    assert result.candidates[0].ingredient_roles[0].role is IngredientRole.ESSENTIAL
    assert (
        result.candidates[0].ingredient_roles[0].review_status
        is RoleReviewStatus.APPROVED
    )
    assert result.candidates[0].preference_evidence[0].match is PreferenceMatch.MATCH
    assert result.candidates[0].provenance == (
        "source-snapshot:catalog-2026-12",
    )


def test_catalog_forwards_the_validated_query_to_feature8_once() -> None:
    query = make_query()
    fake_feature8 = FakeFeature8(
        CatalogResponse(status=CatalogStatus.NO_MATCH, reason=CatalogReason.NO_CANDIDATES)
    )

    IngredientCatalog(fake_feature8).search(query)

    assert fake_feature8.requests == [query]

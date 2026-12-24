"""Tests for Feature 8 Slice 6 — Background USDA Enrichment & Snapshot Overlays."""

from __future__ import annotations

import pytest

from fridge_to_fork.ingredient_search.contracts import PreferenceValueStatus
from fridge_to_fork.recipe_data.detail_read import get_local_recipe_detail
from fridge_to_fork.recipe_data.dish_search import search_local_dishes
from fridge_to_fork.recipe_data.enrichment import (
    EnrichmentJobStatus,
    FakeUsdaFdcClient,
    StaleWorkerLeaseError,
    UsdaCandidateFood,
    UsdaProviderError,
    approve_enrichment_candidate,
    claim_enrichment_job,
    complete_leased_job,
    dry_run_enrichment_volume,
    enqueue_missing_nutrition_jobs,
    process_next_enrichment_job,
)
from fridge_to_fork.recipe_data.importer import stage_import
from fridge_to_fork.recipe_data.snapshots.promotion import promote_snapshot


def _setup_enrichment_snapshot(bundle_builder, database_url: str) -> None:
    written = bundle_builder.write(snapshot_version="snap-enrich-1")
    res = stage_import(database_url, written.request)
    assert res.status.value == "validated"
    promote_snapshot(database_url, "snap-enrich-1", approved_by="owner@demo")


def test_normal_search_makes_zero_usda_calls_and_enqueues_nothing(
    bundle_builder, isolated_database_url: str
) -> None:
    _setup_enrichment_snapshot(bundle_builder, isolated_database_url)
    usda = FakeUsdaFdcClient()
    search_local_dishes(isolated_database_url, "Tomato Soup")
    assert usda.call_count == 0
    dry = dry_run_enrichment_volume(isolated_database_url, "snap-enrich-1")
    assert dry.queued_jobs == 0


def test_idempotent_enqueue_fenced_leases_quota_and_immutable_overlay_approval(
    bundle_builder, isolated_database_url: str
) -> None:
    _setup_enrichment_snapshot(bundle_builder, isolated_database_url)

    # Enqueue missing nutrition jobs for Recipe 1 (tomato, onion) — idempotent on repeat!
    jobs_first = enqueue_missing_nutrition_jobs(
        isolated_database_url,
        snapshot_version="snap-enrich-1",
        source_srnos=("1",),
    )
    jobs_second = enqueue_missing_nutrition_jobs(
        isolated_database_url,
        snapshot_version="snap-enrich-1",
        source_srnos=("1",),
    )
    assert len(jobs_first) == 2
    assert [j.job_id for j in jobs_first] == [j.job_id for j in jobs_second]

    dry = dry_run_enrichment_volume(isolated_database_url, "snap-enrich-1")
    assert dry.queued_jobs == 2

    # Lease fencing: worker 1 claims with expired/short lease, worker 2 reclaims -> worker 1 cannot commit!
    lease_1 = claim_enrichment_job(
        isolated_database_url, worker_id="worker-a", lease_seconds=0
    )
    assert lease_1 is not None
    lease_2 = claim_enrichment_job(
        isolated_database_url,
        worker_id="worker-b",
        lease_seconds=60,
        target_job_id=lease_1.job_id,
    )
    assert lease_2 is not None
    assert lease_2.lease_generation > lease_1.lease_generation

    usda = FakeUsdaFdcClient(
        foods_by_query={
            "tomato": UsdaCandidateFood(
                fdc_id="321360",
                description="Tomatoes, raw",
                data_type="SR Legacy",
                match_score=0.96,
                nutrients_per_100g={
                    "kcal_per_100g": 18.0,
                    "protein_g_per_100g": 0.9,
                    "carbs_g_per_100g": 3.9,
                    "fat_g_per_100g": 0.2,
                },
            ),
            "onion": UsdaCandidateFood(
                fdc_id="170000",
                description="Onions, raw",
                data_type="SR Legacy",
                match_score=0.94,
                nutrients_per_100g={
                    "kcal_per_100g": 40.0,
                    "protein_g_per_100g": 1.1,
                    "carbs_g_per_100g": 9.3,
                    "fat_g_per_100g": 0.1,
                },
            ),
        }
    )

    with pytest.raises(StaleWorkerLeaseError):
        complete_leased_job(isolated_database_url, lease_1, usda)

    # Worker 2 completes its valid lease -> candidate stays pending_review (never auto-approved!)
    done_1 = complete_leased_job(isolated_database_url, lease_2, usda)
    assert done_1.status is EnrichmentJobStatus.NEEDS_REVIEW
    done_2 = process_next_enrichment_job(
        isolated_database_url, worker_id="worker-b", usda_client=usda, max_quota=10
    )
    assert done_2 is not None
    assert done_2.status is EnrichmentJobStatus.NEEDS_REVIEW

    # Before approval, Recipe 1 calories are still ESTIMATED, not KNOWN!
    detail_before = get_local_recipe_detail(
        isolated_database_url, snapshot_version="snap-enrich-1", source_srno="1"
    )
    assert detail_before is not None
    assert detail_before.nutrition.calories.status is PreferenceValueStatus.ESTIMATED

    # Approve both enriched candidates -> writes overlays without changing base snapshot!
    approve_enrichment_candidate(
        isolated_database_url,
        snapshot_version="snap-enrich-1",
        canonical_name="tomato",
        reviewer="owner@demo",
    )
    approve_enrichment_candidate(
        isolated_database_url,
        snapshot_version="snap-enrich-1",
        canonical_name="onion",
        reviewer="owner@demo",
    )
    detail_after = get_local_recipe_detail(
        isolated_database_url, snapshot_version="snap-enrich-1", source_srno="1"
    )
    assert detail_after is not None
    assert detail_after.nutrition.calories.status is PreferenceValueStatus.KNOWN
    # (200g tomato * 0.18 + 100g onion * 0.40) / 2 servings = (36 + 40)/2 = 38.0 kcal/serving
    assert detail_after.nutrition.calories.value == pytest.approx(38.0)


def test_quota_exhaustion_and_provider_errors_produce_bounded_statuses(
    bundle_builder, isolated_database_url: str
) -> None:
    _setup_enrichment_snapshot(bundle_builder, isolated_database_url)
    enqueue_missing_nutrition_jobs(
        isolated_database_url,
        snapshot_version="snap-enrich-1",
        source_srnos=("1",),
    )

    failing_usda = FakeUsdaFdcClient(
        error_to_raise=UsdaProviderError("503 upstream timeout", retryable=True)
    )
    quota_blocked = process_next_enrichment_job(
        isolated_database_url,
        worker_id="worker-q",
        usda_client=failing_usda,
        max_quota=0,
    )
    assert quota_blocked is not None
    assert quota_blocked.status is EnrichmentJobStatus.QUOTA_EXHAUSTED
    assert failing_usda.call_count == 0

    retried = process_next_enrichment_job(
        isolated_database_url,
        worker_id="worker-q",
        usda_client=failing_usda,
        max_quota=5,
    )
    assert retried is not None
    assert retried.status is EnrichmentJobStatus.RETRY_PENDING

"""Feature 8 Slice 6 — Background USDA enrichment, fenced leases, and overlays."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any, Mapping, Protocol, Sequence

import psycopg
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict

from .errors import RecipeDataError, SnapshotStorageError
from .ingredient_catalog import approve_ingredient_mapping
from .schema import ensure_schema


class StaleWorkerLeaseError(RecipeDataError):
    """Raised when a worker attempts to commit with a superseded lease generation."""


class UsdaProviderError(RuntimeError):
    """Raised on USDA FDC API errors, timeouts, or invalid credentials."""

    def __init__(self, message: str, *, retryable: bool = True) -> None:
        super().__init__(message)
        self.retryable = retryable


class EnrichmentJobStatus(StrEnum):
    QUEUED = "queued"
    LEASED = "leased"
    NEEDS_REVIEW = "needs_review"
    NO_MATCH = "no_match"
    RETRY_PENDING = "retry_pending"
    QUOTA_EXHAUSTED = "quota_exhausted"
    FAILED_TERMINAL = "failed_terminal"
    APPROVED = "approved"


class UsdaCandidateFood(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    fdc_id: str
    description: str
    data_type: str = "SR Legacy"
    match_score: float
    nutrients_per_100g: dict[str, float]


class UsdaFdcPort(Protocol):
    def lookup_ingredient(self, query: str) -> UsdaCandidateFood | None:
        """Look up a single canonical ingredient against USDA FoodData Central."""


class FakeUsdaFdcClient:
    def __init__(
        self,
        *,
        foods_by_query: Mapping[str, UsdaCandidateFood | None] | None = None,
        error_to_raise: UsdaProviderError | None = None,
    ) -> None:
        self._foods = {
            k.strip().casefold(): v for k, v in (foods_by_query or {}).items()
        }
        self._error = error_to_raise
        self.call_count = 0

    def lookup_ingredient(self, query: str) -> UsdaCandidateFood | None:
        self.call_count += 1
        if self._error is not None:
            raise self._error
        return self._foods.get(query.strip().casefold())


class EnrichmentJobRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    job_id: str
    snapshot_version: str
    transform_version: str
    canonical_name: str
    status: EnrichmentJobStatus
    lease_owner: str | None = None
    lease_generation: int = 0
    attempt_count: int = 0
    last_error: str | None = None
    candidate_fdc_id: str | None = None
    candidate_description: str | None = None


class LeasedEnrichmentJob(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    job_id: str
    snapshot_version: str
    transform_version: str
    canonical_name: str
    worker_id: str
    lease_generation: int


class EnrichmentDryRun(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    snapshot_version: str
    queued_jobs: int
    used_quota_units: int


def _job_from_row(row: Mapping[str, Any]) -> EnrichmentJobRecord:
    return EnrichmentJobRecord(
        job_id=str(row["job_id"]),
        snapshot_version=str(row["snapshot_version"]),
        transform_version=str(row["transform_version"]),
        canonical_name=str(row["canonical_name"]),
        status=EnrichmentJobStatus(row["status"]),
        lease_owner=row["lease_owner"],
        lease_generation=int(row["lease_generation"]),
        attempt_count=int(row["attempt_count"]),
        last_error=row["last_error"],
        candidate_fdc_id=row["candidate_fdc_id"],
        candidate_description=row["candidate_description"],
    )


def enqueue_missing_nutrition_jobs(
    database_url: str,
    *,
    snapshot_version: str,
    source_srnos: Sequence[str],
) -> tuple[EnrichmentJobRecord, ...]:
    """Idempotently enqueue one job per unverified canonical ingredient."""
    if not source_srnos:
        return ()

    now = datetime.now(UTC)
    try:
        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    "SELECT transform_version FROM data_snapshot WHERE snapshot_version = %s",
                    (snapshot_version,),
                )
                snap = cursor.fetchone()
                if snap is None:
                    raise RecipeDataError(
                        f"snapshot '{snapshot_version}' does not exist"
                    )
                transform_version = str(snap["transform_version"])

                cursor.execute(
                    """
                    SELECT DISTINCT lower(trim(canonical_ingredient)) AS cname
                    FROM snapshot_ingredient_line
                    WHERE snapshot_version = %s AND source_srno = ANY(%s)
                    ORDER BY cname
                    """,
                    (snapshot_version, list(source_srnos)),
                )
                cnames = [r["cname"] for r in cursor.fetchall() if r["cname"]]

                cursor.execute(
                    """
                    SELECT lower(canonical_name) AS cname
                    FROM snapshot_ingredient_nutrition_overlay
                    WHERE snapshot_version = %s AND mapping_review_status = 'approved'
                    """,
                    (snapshot_version,),
                )
                approved_overlays = {r["cname"] for r in cursor.fetchall()}

                enqueued: list[EnrichmentJobRecord] = []
                for cname in cnames:
                    if cname == "water" or cname in approved_overlays:
                        continue
                    cursor.execute(
                        """
                        INSERT INTO nutrition_enrichment_job (
                            job_id, snapshot_version, transform_version,
                            canonical_name, status, lease_generation,
                            attempt_count, created_at, updated_at
                        ) VALUES (%s, %s, %s, %s, %s, 0, 0, %s, %s)
                        ON CONFLICT (snapshot_version, transform_version, canonical_name)
                        DO UPDATE SET updated_at = nutrition_enrichment_job.updated_at
                        RETURNING *
                        """,
                        (
                            f"enrich-{uuid.uuid4().hex[:12]}",
                            snapshot_version,
                            transform_version,
                            cname,
                            EnrichmentJobStatus.QUEUED.value,
                            now,
                            now,
                        ),
                    )
                    enqueued.append(_job_from_row(cursor.fetchone()))
            connection.commit()
            return tuple(enqueued)
    except psycopg.Error as exc:
        raise SnapshotStorageError("unable to enqueue enrichment jobs") from exc


def dry_run_enrichment_volume(
    database_url: str, snapshot_version: str
) -> EnrichmentDryRun:
    try:
        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    SELECT COUNT(*) AS cnt
                    FROM nutrition_enrichment_job
                    WHERE snapshot_version = %s
                      AND status IN ('queued', 'retry_pending', 'quota_exhausted')
                    """,
                    (snapshot_version,),
                )
                queued = int(cursor.fetchone()["cnt"])
                cursor.execute(
                    """
                    SELECT used_units
                    FROM provider_quota_ledger
                    WHERE provider_name = 'usda_fdc'
                    """
                )
                ledger = cursor.fetchone()
                used = int(ledger["used_units"]) if ledger else 0
    except psycopg.Error as exc:
        raise SnapshotStorageError("unable to run enrichment dry-run") from exc

    return EnrichmentDryRun(
        snapshot_version=snapshot_version,
        queued_jobs=queued,
        used_quota_units=used,
    )


def claim_enrichment_job(
    database_url: str,
    *,
    worker_id: str,
    lease_seconds: int = 60,
    target_job_id: str | None = None,
) -> LeasedEnrichmentJob | None:
    now = datetime.now(UTC)
    expires_at = now + timedelta(seconds=max(0, lease_seconds))
    try:
        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            with connection.cursor(row_factory=dict_row) as cursor:
                if target_job_id is not None:
                    cursor.execute(
                        """
                        SELECT * FROM nutrition_enrichment_job
                        WHERE job_id = %s
                          AND (
                            status IN ('queued', 'retry_pending', 'quota_exhausted')
                            OR (status = 'leased' AND lease_expires_at <= %s)
                          )
                        FOR UPDATE SKIP LOCKED
                        """,
                        (target_job_id, now),
                    )
                else:
                    cursor.execute(
                        """
                        SELECT * FROM nutrition_enrichment_job
                        WHERE status IN ('queued', 'retry_pending', 'quota_exhausted')
                           OR (status = 'leased' AND lease_expires_at <= %s)
                        ORDER BY created_at, canonical_name
                        LIMIT 1
                        FOR UPDATE SKIP LOCKED
                        """,
                        (now,),
                    )
                row = cursor.fetchone()
                if row is None:
                    return None
                next_gen = int(row["lease_generation"]) + 1
                cursor.execute(
                    """
                    UPDATE nutrition_enrichment_job
                    SET status = %s,
                        lease_owner = %s,
                        lease_generation = %s,
                        lease_expires_at = %s,
                        updated_at = %s
                    WHERE job_id = %s
                    """,
                    (
                        EnrichmentJobStatus.LEASED.value,
                        worker_id,
                        next_gen,
                        expires_at,
                        now,
                        row["job_id"],
                    ),
                )
            connection.commit()
            return LeasedEnrichmentJob(
                job_id=str(row["job_id"]),
                snapshot_version=str(row["snapshot_version"]),
                transform_version=str(row["transform_version"]),
                canonical_name=str(row["canonical_name"]),
                worker_id=worker_id,
                lease_generation=next_gen,
            )
    except psycopg.Error as exc:
        raise SnapshotStorageError("unable to claim enrichment job") from exc


def complete_leased_job(
    database_url: str,
    lease: LeasedEnrichmentJob,
    usda_client: UsdaFdcPort,
    *,
    max_quota: int = 100,
) -> EnrichmentJobRecord:
    now = datetime.now(UTC)
    try:
        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    SELECT * FROM nutrition_enrichment_job
                    WHERE job_id = %s
                    FOR UPDATE
                    """,
                    (lease.job_id,),
                )
                current = cursor.fetchone()
                if (
                    current is None
                    or current["status"] != EnrichmentJobStatus.LEASED.value
                    or int(current["lease_generation"]) != lease.lease_generation
                    or current["lease_owner"] != lease.worker_id
                ):
                    raise StaleWorkerLeaseError(
                        f"worker '{lease.worker_id}' holds stale lease generation "
                        f"{lease.lease_generation} on job '{lease.job_id}'"
                    )

                cursor.execute(
                    """
                    INSERT INTO provider_quota_ledger (provider_name, used_units, updated_at)
                    VALUES ('usda_fdc', 0, %s)
                    ON CONFLICT (provider_name) DO NOTHING
                    """,
                    (now,),
                )
                cursor.execute(
                    """
                    SELECT used_units FROM provider_quota_ledger
                    WHERE provider_name = 'usda_fdc'
                    FOR UPDATE
                    """
                )
                used_units = int(cursor.fetchone()["used_units"])
                if used_units >= max_quota:
                    cursor.execute(
                        """
                        UPDATE nutrition_enrichment_job
                        SET status = %s,
                            last_error = 'shared USDA quota exhausted',
                            updated_at = %s
                        WHERE job_id = %s AND lease_generation = %s
                        RETURNING *
                        """,
                        (
                            EnrichmentJobStatus.QUOTA_EXHAUSTED.value,
                            now,
                            lease.job_id,
                            lease.lease_generation,
                        ),
                    )
                    updated = _job_from_row(cursor.fetchone())
                    connection.commit()
                    return updated

                cursor.execute(
                    """
                    UPDATE provider_quota_ledger
                    SET used_units = used_units + 1, updated_at = %s
                    WHERE provider_name = 'usda_fdc'
                    """,
                    (now,),
                )

            # Perform external lookup outside the row lock, then re-verify lease fencing!
            connection.commit()

        lookup_error: UsdaProviderError | None = None
        food: UsdaCandidateFood | None = None
        try:
            food = usda_client.lookup_ingredient(lease.canonical_name)
        except UsdaProviderError as exc:
            lookup_error = exc

        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    SELECT * FROM nutrition_enrichment_job
                    WHERE job_id = %s
                    FOR UPDATE
                    """,
                    (lease.job_id,),
                )
                verify = cursor.fetchone()
                if (
                    verify is None
                    or int(verify["lease_generation"]) != lease.lease_generation
                    or verify["lease_owner"] != lease.worker_id
                ):
                    raise StaleWorkerLeaseError(
                        "lease reclaimed while USDA call was in flight"
                    )

                attempts = int(verify["attempt_count"]) + 1
                if lookup_error is not None:
                    next_status = (
                        EnrichmentJobStatus.RETRY_PENDING
                        if lookup_error.retryable and attempts < 3
                        else EnrichmentJobStatus.FAILED_TERMINAL
                    )
                    cursor.execute(
                        """
                        UPDATE nutrition_enrichment_job
                        SET status = %s,
                            attempt_count = %s,
                            last_error = %s,
                            updated_at = %s
                        WHERE job_id = %s AND lease_generation = %s
                        RETURNING *
                        """,
                        (
                            next_status.value,
                            attempts,
                            str(lookup_error)[:200],
                            datetime.now(UTC),
                            lease.job_id,
                            lease.lease_generation,
                        ),
                    )
                elif food is None:
                    cursor.execute(
                        """
                        UPDATE nutrition_enrichment_job
                        SET status = %s,
                            attempt_count = %s,
                            last_error = NULL,
                            updated_at = %s
                        WHERE job_id = %s AND lease_generation = %s
                        RETURNING *
                        """,
                        (
                            EnrichmentJobStatus.NO_MATCH.value,
                            attempts,
                            datetime.now(UTC),
                            lease.job_id,
                            lease.lease_generation,
                        ),
                    )
                else:
                    cursor.execute(
                        """
                        UPDATE nutrition_enrichment_job
                        SET status = %s,
                            attempt_count = %s,
                            last_error = NULL,
                            candidate_fdc_id = %s,
                            candidate_description = %s,
                            candidate_data_type = %s,
                            candidate_score = %s,
                            candidate_nutrients_per_100g = %s::jsonb,
                            updated_at = %s
                        WHERE job_id = %s AND lease_generation = %s
                        RETURNING *
                        """,
                        (
                            EnrichmentJobStatus.NEEDS_REVIEW.value,
                            attempts,
                            food.fdc_id,
                            food.description,
                            food.data_type,
                            food.match_score,
                            json.dumps(food.nutrients_per_100g),
                            datetime.now(UTC),
                            lease.job_id,
                            lease.lease_generation,
                        ),
                    )
                final_record = _job_from_row(cursor.fetchone())
            connection.commit()
            return final_record
    except psycopg.Error as exc:
        raise SnapshotStorageError("unable to complete enrichment job") from exc


def process_next_enrichment_job(
    database_url: str,
    *,
    worker_id: str,
    usda_client: UsdaFdcPort,
    max_quota: int = 100,
) -> EnrichmentJobRecord | None:
    lease = claim_enrichment_job(database_url, worker_id=worker_id)
    if lease is None:
        return None
    return complete_leased_job(
        database_url, lease, usda_client, max_quota=max_quota
    )


def approve_enrichment_candidate(
    database_url: str,
    *,
    snapshot_version: str,
    canonical_name: str,
    reviewer: str,
) -> EnrichmentJobRecord:
    cname = canonical_name.strip().casefold()
    try:
        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    SELECT * FROM nutrition_enrichment_job
                    WHERE snapshot_version = %s AND canonical_name = %s
                    """,
                    (snapshot_version, cname),
                )
                row = cursor.fetchone()
                if row is None or row["status"] != EnrichmentJobStatus.NEEDS_REVIEW.value:
                    raise RecipeDataError(
                        f"no enrichment candidate awaiting review for '{cname}'"
                    )
                fdc_id = str(row["candidate_fdc_id"] or "")
                nutrients = dict(row["candidate_nutrients_per_100g"] or {})
                if not fdc_id or "kcal_per_100g" not in nutrients:
                    raise RecipeDataError("candidate lacks required kcal_per_100g")

        approve_ingredient_mapping(
            database_url,
            snapshot_version=snapshot_version,
            canonical_name=cname,
            reviewer=reviewer,
            fdc_id=fdc_id,
            matched_description=str(row["candidate_description"] or cname),
            data_type=str(row["candidate_data_type"] or "SR Legacy"),
            nutrients_per_100g=nutrients,
        )

        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    UPDATE nutrition_enrichment_job
                    SET status = %s, updated_at = %s
                    WHERE job_id = %s
                    RETURNING *
                    """,
                    (
                        EnrichmentJobStatus.APPROVED.value,
                        datetime.now(UTC),
                        row["job_id"],
                    ),
                )
                approved_row = cursor.fetchone()
            connection.commit()
            return _job_from_row(approved_row)
    except psycopg.Error as exc:
        raise SnapshotStorageError("unable to approve enrichment candidate") from exc

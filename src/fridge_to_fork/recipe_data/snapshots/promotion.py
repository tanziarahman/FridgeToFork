"""Explicit, atomic promotion of a validated recipe snapshot."""

from __future__ import annotations

import psycopg
from psycopg.rows import dict_row

from ..errors import SnapshotPromotionError, SnapshotStorageError
from ..importer.models import (
    ImportRunStatus,
    SnapshotRecord,
    SnapshotReviewStatus,
)
from ..schema import ensure_schema
from .repository import snapshot_record_from_row


def promote_snapshot(
    database_url: str,
    snapshot_version: str,
    *,
    approved_by: str,
) -> SnapshotRecord:
    reviewer = approved_by.strip()
    if not reviewer:
        raise SnapshotPromotionError("approved_by must not be blank")
    try:
        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    SELECT s.*, r.run_id, r.status AS run_status,
                           r.expected_rows, r.accepted_rows, r.rejected_rows
                    FROM data_snapshot AS s
                    JOIN import_run AS r ON r.run_id = s.import_run_id
                    WHERE s.snapshot_version = %s
                    FOR UPDATE OF s, r
                    """,
                    (snapshot_version,),
                )
                row = cursor.fetchone()
                if row is None:
                    raise SnapshotPromotionError(
                        f"snapshot {snapshot_version!r} is not staged"
                    )
                if (
                    row["run_status"] == ImportRunStatus.PROMOTED.value
                    and row["review_status"] == SnapshotReviewStatus.PROMOTED.value
                ):
                    return snapshot_record_from_row(row)
                if (
                    row["run_status"] != ImportRunStatus.VALIDATED.value
                    or row["review_status"]
                    not in {
                        SnapshotReviewStatus.PENDING_REVIEW.value,
                        SnapshotReviewStatus.APPROVED.value,
                    }
                ):
                    raise SnapshotPromotionError(
                        "only a completed validated snapshot can be promoted"
                    )
                if (
                    row["rejected_rows"] != 0
                    or row["accepted_rows"] + row["rejected_rows"]
                    != row["expected_rows"]
                    or row["accepted_rows"] != row["recipe_count"]
                ):
                    raise SnapshotPromotionError(
                        "incomplete import run cannot be promoted"
                    )
                cursor.execute(
                    """
                    SELECT COUNT(*) AS recipe_count
                    FROM snapshot_recipe
                    WHERE snapshot_version = %s
                    """,
                    (snapshot_version,),
                )
                staged_recipes = cursor.fetchone()["recipe_count"]
                cursor.execute(
                    """
                    SELECT COUNT(*) AS line_count
                    FROM snapshot_ingredient_line
                    WHERE snapshot_version = %s
                    """,
                    (snapshot_version,),
                )
                staged_lines = cursor.fetchone()["line_count"]
                if (
                    staged_recipes != row["recipe_count"]
                    or staged_lines != row["ingredient_line_count"]
                ):
                    raise SnapshotPromotionError(
                        "staged snapshot rows are incomplete; promotion refused"
                    )

                cursor.execute(
                    """
                    UPDATE import_run
                    SET status = %s, approved_by = %s,
                        approved_at = CURRENT_TIMESTAMP,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE run_id = %s
                    """,
                    (
                        ImportRunStatus.PROMOTED.value,
                        reviewer,
                        row["import_run_id"],
                    ),
                )
                cursor.execute(
                    """
                    UPDATE data_snapshot
                    SET review_status = %s
                    WHERE snapshot_version = %s
                    """,
                    (SnapshotReviewStatus.PROMOTED.value, snapshot_version),
                )
                cursor.execute(
                    """
                    INSERT INTO active_snapshot_pointer (
                        slot, snapshot_version, changed_by, changed_at
                    )
                    VALUES ('active', %s, %s, CURRENT_TIMESTAMP)
                    ON CONFLICT (slot) DO UPDATE SET
                        snapshot_version = EXCLUDED.snapshot_version,
                        changed_by = EXCLUDED.changed_by,
                        changed_at = EXCLUDED.changed_at
                    """,
                    (snapshot_version, reviewer),
                )
                updated = dict(row)
                updated["review_status"] = SnapshotReviewStatus.PROMOTED.value
                return snapshot_record_from_row(updated)
    except psycopg.Error as exc:
        raise SnapshotStorageError(
            "database operation failed while promoting snapshot"
        ) from exc

"""Durable read helpers for import runs and staged recipe snapshots."""

from __future__ import annotations

from typing import Any

import psycopg
from psycopg.rows import dict_row

from ..errors import SnapshotStorageError
from ..importer.models import (
    ActiveSnapshotRecord,
    ImportRunRecord,
    ImportRunStatus,
    IngredientLineRecord,
    RecipeRecord,
    SnapshotRecord,
    SnapshotReviewStatus,
)
from ..schema import ensure_schema


def run_record_from_row(row: dict[str, Any]) -> ImportRunRecord:
    return ImportRunRecord(
        run_id=row["run_id"],
        snapshot_version=row["snapshot_version"],
        status=ImportRunStatus(row["status"]),
        input_hashes=row["input_hashes"],
        output_hashes=row["output_hashes"],
        source_bundle_version=row["source_bundle_version"],
        transform_version=row["transform_version"],
        mapping_version=row["mapping_version"],
        expected_rows=row["expected_rows"],
        accepted_rows=row["accepted_rows"],
        rejected_rows=row["rejected_rows"],
        report_path=row["report_path"],
        approved_by=row["approved_by"],
        approved_at=row["approved_at"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        report=row["report"],
    )


def snapshot_record_from_row(row: dict[str, Any]) -> SnapshotRecord:
    return SnapshotRecord(
        snapshot_version=row["snapshot_version"],
        source_hash=row["source_hash"],
        source_bundle_version=row["source_bundle_version"],
        transform_version=row["transform_version"],
        mapping_version=row["mapping_version"],
        import_run_id=row["import_run_id"],
        recipe_count=row["recipe_count"],
        ingredient_line_count=row["ingredient_line_count"],
        review_status=SnapshotReviewStatus(row["review_status"]),
        created_at=row["created_at"],
    )


def get_import_run(database_url: str, run_id: str) -> ImportRunRecord | None:
    try:
        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    "SELECT * FROM import_run WHERE run_id = %s", (run_id,)
                )
                row = cursor.fetchone()
        return run_record_from_row(row) if row is not None else None
    except psycopg.Error as exc:
        raise SnapshotStorageError("unable to read import run") from exc


def get_snapshot(database_url: str, snapshot_version: str) -> SnapshotRecord | None:
    try:
        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    "SELECT * FROM data_snapshot WHERE snapshot_version = %s",
                    (snapshot_version,),
                )
                row = cursor.fetchone()
        return snapshot_record_from_row(row) if row is not None else None
    except psycopg.Error as exc:
        raise SnapshotStorageError("unable to read snapshot") from exc


def get_active_snapshot(database_url: str) -> ActiveSnapshotRecord | None:
    try:
        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    SELECT snapshot_version, changed_by, changed_at
                    FROM active_snapshot_pointer
                    WHERE slot = 'active'
                    """
                )
                row = cursor.fetchone()
        if row is None:
            return None
        return ActiveSnapshotRecord(
            snapshot_version=row["snapshot_version"],
            changed_by=row["changed_by"],
            changed_at=row["changed_at"],
        )
    except psycopg.Error as exc:
        raise SnapshotStorageError("unable to read active snapshot") from exc


def load_snapshot_recipes(
    database_url: str, snapshot_version: str
) -> list[RecipeRecord]:
    try:
        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    SELECT snapshot_version, recipe_id, source_srno, recipe_name,
                           translated_recipe_name, ingredients_raw,
                           translated_ingredients, prep_time_mins, cook_time_mins,
                           total_time_mins, servings, cuisine, course, diet,
                           instructions, translated_instructions, source_url,
                           translation_status, ingredient_matching_eligible
                    FROM snapshot_recipe
                    WHERE snapshot_version = %s
                    ORDER BY length(source_srno), source_srno
                    """,
                    (snapshot_version,),
                )
                rows = cursor.fetchall()
        return [RecipeRecord(**row) for row in rows]
    except psycopg.Error as exc:
        raise SnapshotStorageError("unable to read snapshot recipes") from exc


def load_snapshot_ingredient_lines(
    database_url: str, snapshot_version: str
) -> list[IngredientLineRecord]:
    try:
        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    SELECT snapshot_version, recipe_id, source_srno, line_no,
                           raw_text, canonical_ingredient AS ingredient_name,
                           synonyms, quantity AS qty, unit,
                           grams_estimate AS grams, conversion_status
                    FROM snapshot_ingredient_line
                    WHERE snapshot_version = %s
                    ORDER BY length(source_srno), source_srno, line_no
                    """,
                    (snapshot_version,),
                )
                rows = cursor.fetchall()
        return [IngredientLineRecord(**row) for row in rows]
    except psycopg.Error as exc:
        raise SnapshotStorageError(
            "unable to read snapshot ingredient lines"
        ) from exc

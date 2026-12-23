"""Persist validated or rejected recipe-data import runs and staging rows."""

from __future__ import annotations

from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from ..errors import SnapshotStorageError
from ..importer.models import ImportRunStatus, SnapshotReviewStatus
from ..importer.records import PreparedImport
from ..schema import ensure_schema


def _json(value: Any) -> Jsonb:
    return Jsonb(value)


def _upsert_import_run(
    cursor: psycopg.Cursor[dict[str, Any]],
    prepared: PreparedImport,
) -> None:
    manifest = prepared.manifest
    cursor.execute(
        "SELECT status FROM import_run WHERE run_id = %s FOR UPDATE",
        (manifest.run_id,),
    )
    existing = cursor.fetchone()
    if existing is not None and existing["status"] == ImportRunStatus.PROMOTED.value:
        raise SnapshotStorageError("import run is already promoted and immutable")
    cursor.execute(
        """
        INSERT INTO import_run (
            run_id, snapshot_version, input_hashes, output_hashes,
            source_bundle_version, transform_version, mapping_version,
            status, lineage_status, expected_rows, accepted_rows, rejected_rows,
            report_path, report, approved_by, approved_at, created_at, updated_at
        )
        VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
            NULL, NULL, %s, %s
        )
        ON CONFLICT (run_id) DO UPDATE SET
            snapshot_version = EXCLUDED.snapshot_version,
            input_hashes = EXCLUDED.input_hashes,
            output_hashes = EXCLUDED.output_hashes,
            source_bundle_version = EXCLUDED.source_bundle_version,
            transform_version = EXCLUDED.transform_version,
            mapping_version = EXCLUDED.mapping_version,
            status = EXCLUDED.status,
            lineage_status = EXCLUDED.lineage_status,
            expected_rows = EXCLUDED.expected_rows,
            accepted_rows = EXCLUDED.accepted_rows,
            rejected_rows = EXCLUDED.rejected_rows,
            report_path = EXCLUDED.report_path,
            report = EXCLUDED.report,
            approved_by = NULL,
            approved_at = NULL,
            updated_at = EXCLUDED.updated_at
        """,
        (
            manifest.run_id,
            manifest.snapshot_version,
            _json(prepared.input_hashes),
            _json(manifest.output_hashes),
            manifest.source_bundle_version,
            manifest.transform_version,
            manifest.mapping_version,
            prepared.status.value,
            prepared.status.value,
            manifest.expected_rows,
            manifest.accepted_rows,
            manifest.rejected_rows,
            manifest.report_path,
            _json(prepared.report.model_dump(mode="json")),
            manifest.created_at,
            manifest.created_at,
        ),
    )


def _delete_existing_pending_snapshot(
    cursor: psycopg.Cursor[dict[str, Any]],
    snapshot_version: str,
) -> None:
    cursor.execute(
        """
        SELECT review_status
        FROM data_snapshot
        WHERE snapshot_version = %s
        FOR UPDATE
        """,
        (snapshot_version,),
    )
    existing = cursor.fetchone()
    if existing is None:
        return
    if existing["review_status"] != SnapshotReviewStatus.PENDING_REVIEW.value:
        raise SnapshotStorageError(
            "snapshot version is already finalized and immutable"
        )
    cursor.execute(
        "DELETE FROM data_snapshot WHERE snapshot_version = %s",
        (snapshot_version,),
    )


def _insert_snapshot(
    connection: psycopg.Connection,
    prepared: PreparedImport,
) -> None:
    manifest = prepared.manifest
    with connection.cursor(row_factory=dict_row) as cursor:
        _delete_existing_pending_snapshot(cursor, manifest.snapshot_version)
        _upsert_import_run(cursor, prepared)
        cursor.execute(
            """
            INSERT INTO data_snapshot (
                snapshot_version, source_hash, source_bundle_version,
                transform_version, mapping_version, import_run_id,
                recipe_count, ingredient_line_count, quality_report,
                review_status, created_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                manifest.snapshot_version,
                prepared.input_hashes.get("source_recipes", ""),
                manifest.source_bundle_version,
                manifest.transform_version,
                manifest.mapping_version,
                manifest.run_id,
                len(prepared.recipes),
                len(prepared.ingredient_lines),
                _json(prepared.report.model_dump(mode="json")),
                SnapshotReviewStatus.PENDING_REVIEW.value,
                manifest.created_at,
            ),
        )
        _insert_recipes(cursor, prepared)
        _insert_ingredient_lines(cursor, prepared)
        _insert_nutrition(cursor, prepared)


def _insert_recipes(
    cursor: psycopg.Cursor[dict[str, Any]], prepared: PreparedImport
) -> None:
    if not prepared.recipes:
        return
    cursor.executemany(
        """
        INSERT INTO snapshot_recipe (
            snapshot_version, source_srno, recipe_id, recipe_name,
            translated_recipe_name, ingredients_raw, translated_ingredients,
            prep_time_mins, cook_time_mins, total_time_mins, servings, cuisine,
            course, diet, instructions, translated_instructions, source_url,
            translation_status, ingredient_matching_eligible
        )
        VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s
        )
        """,
        [
            (
                recipe.snapshot_version,
                recipe.source_srno,
                recipe.recipe_id,
                recipe.recipe_name,
                recipe.translated_recipe_name,
                recipe.ingredients_raw,
                recipe.translated_ingredients,
                recipe.prep_time_mins,
                recipe.cook_time_mins,
                recipe.total_time_mins,
                recipe.servings,
                recipe.cuisine,
                recipe.course,
                recipe.diet,
                recipe.instructions,
                recipe.translated_instructions,
                recipe.source_url,
                recipe.translation_status,
                recipe.ingredient_matching_eligible,
            )
            for recipe in prepared.recipes
        ],
    )


def _insert_ingredient_lines(
    cursor: psycopg.Cursor[dict[str, Any]], prepared: PreparedImport
) -> None:
    if not prepared.ingredient_lines:
        return
    cursor.executemany(
        """
        INSERT INTO snapshot_ingredient_line (
            snapshot_version, source_srno, recipe_id, line_no, raw_text,
            canonical_ingredient, synonyms, quantity, unit, grams_estimate,
            conversion_status
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        [
            (
                line.snapshot_version,
                line.source_srno,
                line.recipe_id,
                line.line_no,
                line.raw_text,
                line.ingredient_name,
                line.synonyms,
                line.qty,
                line.unit,
                line.grams,
                line.conversion_status,
            )
            for line in prepared.ingredient_lines
        ],
    )


def _insert_nutrition(
    cursor: psycopg.Cursor[dict[str, Any]], prepared: PreparedImport
) -> None:
    version = prepared.manifest.snapshot_version
    if prepared.recipe_nutrition:
        cursor.executemany(
            """
            INSERT INTO snapshot_recipe_nutrition (
                snapshot_version, source_srno, recipe_name, calories_per_serving,
                calories_complete, macro_check
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            [
                (
                    version,
                    item.source_srno,
                    item.recipe_name,
                    item.calories_per_serving,
                    item.calories_complete,
                    item.macro_check,
                )
                for item in prepared.recipe_nutrition
            ],
        )
    if not prepared.nutrient_mappings:
        return
    cursor.executemany(
        """
        INSERT INTO snapshot_ingredient_nutrition (
            snapshot_version, canonical_name, matched_description, fdc_id,
            data_type, match_score, query, total_grams, nutrients_per_100g,
            mapping_review_status, mapping_version
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        [
            (
                version,
                item.name,
                item.matched_description,
                item.fdc_id,
                item.data_type,
                item.match_score,
                item.query,
                item.total_grams,
                _json(item.nutrients_per_100g),
                item.review_status,
                prepared.manifest.mapping_version,
            )
            for item in prepared.nutrient_mappings
        ],
    )


def persist_prepared_import(database_url: str, prepared: PreparedImport) -> None:
    try:
        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            if prepared.status is ImportRunStatus.VALIDATED:
                _insert_snapshot(connection, prepared)
            else:
                with connection.cursor(row_factory=dict_row) as cursor:
                    _upsert_import_run(cursor, prepared)
    except psycopg.Error as exc:
        raise SnapshotStorageError(
            "database operation failed while staging recipe-data snapshot"
        ) from exc

"""PostgreSQL schema bootstrap for durable recipe-data snapshots.

The approved runtime has no migration framework yet, so this idempotent DDL is
applied inside the same transaction as each snapshot operation. Tables are
unqualified so an isolated test schema selected through ``search_path`` is
honored.
"""

from __future__ import annotations

import psycopg

SCHEMA_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS import_run (
        run_id TEXT PRIMARY KEY,
        snapshot_version TEXT NOT NULL,
        input_hashes JSONB NOT NULL,
        output_hashes JSONB NOT NULL DEFAULT '{}'::jsonb,
        source_bundle_version TEXT NOT NULL,
        transform_version TEXT NOT NULL,
        mapping_version TEXT NOT NULL,
        status TEXT NOT NULL,
        lineage_status TEXT,
        expected_rows INTEGER NOT NULL,
        accepted_rows INTEGER NOT NULL,
        rejected_rows INTEGER NOT NULL,
        report_path TEXT NOT NULL,
        report JSONB NOT NULL,
        approved_by TEXT,
        approved_at TIMESTAMPTZ,
        created_at TIMESTAMPTZ NOT NULL,
        updated_at TIMESTAMPTZ NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS data_snapshot (
        snapshot_version TEXT PRIMARY KEY,
        source_hash TEXT NOT NULL,
        source_bundle_version TEXT NOT NULL,
        transform_version TEXT NOT NULL,
        mapping_version TEXT NOT NULL,
        import_run_id TEXT NOT NULL REFERENCES import_run(run_id),
        recipe_count INTEGER NOT NULL,
        ingredient_line_count INTEGER NOT NULL,
        quality_report JSONB NOT NULL,
        review_status TEXT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS active_snapshot_pointer (
        slot TEXT PRIMARY KEY CHECK (slot = 'active'),
        snapshot_version TEXT NOT NULL REFERENCES data_snapshot(snapshot_version),
        changed_by TEXT NOT NULL,
        changed_at TIMESTAMPTZ NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS snapshot_recipe (
        snapshot_version TEXT NOT NULL REFERENCES data_snapshot(snapshot_version)
            ON DELETE CASCADE,
        source_srno TEXT NOT NULL,
        recipe_id TEXT NOT NULL,
        recipe_name TEXT NOT NULL,
        translated_recipe_name TEXT NOT NULL,
        ingredients_raw TEXT NOT NULL,
        translated_ingredients TEXT NOT NULL,
        prep_time_mins TEXT NOT NULL,
        cook_time_mins TEXT NOT NULL,
        total_time_mins TEXT NOT NULL,
        servings INTEGER NOT NULL,
        cuisine TEXT NOT NULL,
        course TEXT NOT NULL,
        diet TEXT NOT NULL,
        instructions TEXT NOT NULL,
        translated_instructions TEXT NOT NULL,
        source_url TEXT NOT NULL,
        translation_status TEXT NOT NULL,
        ingredient_matching_eligible BOOLEAN NOT NULL,
        PRIMARY KEY (snapshot_version, source_srno)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS snapshot_ingredient_line (
        snapshot_version TEXT NOT NULL REFERENCES data_snapshot(snapshot_version)
            ON DELETE CASCADE,
        source_srno TEXT NOT NULL,
        recipe_id TEXT NOT NULL,
        line_no INTEGER NOT NULL,
        raw_text TEXT NOT NULL,
        canonical_ingredient TEXT NOT NULL,
        synonyms TEXT NOT NULL,
        quantity DOUBLE PRECISION,
        unit TEXT NOT NULL,
        grams_estimate DOUBLE PRECISION,
        conversion_status TEXT NOT NULL,
        PRIMARY KEY (snapshot_version, source_srno, line_no)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS snapshot_recipe_nutrition (
        snapshot_version TEXT NOT NULL REFERENCES data_snapshot(snapshot_version)
            ON DELETE CASCADE,
        source_srno TEXT NOT NULL,
        recipe_name TEXT NOT NULL,
        calories_per_serving DOUBLE PRECISION,
        calories_complete TEXT NOT NULL,
        macro_check TEXT NOT NULL,
        PRIMARY KEY (snapshot_version, source_srno)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS snapshot_ingredient_nutrition (
        snapshot_version TEXT NOT NULL REFERENCES data_snapshot(snapshot_version)
            ON DELETE CASCADE,
        canonical_name TEXT NOT NULL,
        matched_description TEXT NOT NULL,
        fdc_id TEXT NOT NULL,
        data_type TEXT NOT NULL,
        match_score DOUBLE PRECISION,
        query TEXT NOT NULL,
        total_grams DOUBLE PRECISION,
        nutrients_per_100g JSONB NOT NULL,
        mapping_review_status TEXT NOT NULL,
        mapping_version TEXT NOT NULL,
        PRIMARY KEY (snapshot_version, canonical_name)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS classification_run (
        run_id TEXT PRIMARY KEY,
        snapshot_version TEXT NOT NULL REFERENCES data_snapshot(snapshot_version)
            ON DELETE CASCADE,
        classifier_version TEXT NOT NULL,
        status TEXT NOT NULL,
        eligible_recipes INTEGER NOT NULL,
        completed_recipes INTEGER NOT NULL,
        incomplete_recipes INTEGER NOT NULL,
        cache_hit_recipes INTEGER NOT NULL,
        provider_calls INTEGER NOT NULL,
        report_path TEXT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL,
        updated_at TIMESTAMPTZ NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS snapshot_ingredient_role (
        snapshot_version TEXT NOT NULL REFERENCES data_snapshot(snapshot_version)
            ON DELETE CASCADE,
        source_srno TEXT NOT NULL,
        canonical_name TEXT NOT NULL,
        role TEXT,
        confidence DOUBLE PRECISION,
        method TEXT NOT NULL,
        classifier_version TEXT NOT NULL,
        review_status TEXT NOT NULL,
        run_id TEXT NOT NULL,
        source_run_id TEXT NOT NULL,
        cache_key TEXT NOT NULL,
        reviewer TEXT,
        reason TEXT,
        updated_at TIMESTAMPTZ NOT NULL,
        PRIMARY KEY (snapshot_version, source_srno, canonical_name)
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_snapshot_ingredient_role_cache_key
        ON snapshot_ingredient_role (cache_key)
    """,
    """
    CREATE TABLE IF NOT EXISTS snapshot_ingredient_nutrition_overlay (
        snapshot_version TEXT NOT NULL REFERENCES data_snapshot(snapshot_version)
            ON DELETE CASCADE,
        canonical_name TEXT NOT NULL,
        fdc_id TEXT NOT NULL,
        matched_description TEXT NOT NULL,
        data_type TEXT NOT NULL,
        nutrients_per_100g JSONB NOT NULL,
        mapping_review_status TEXT NOT NULL,
        approved_by TEXT,
        transform_version TEXT NOT NULL,
        updated_at TIMESTAMPTZ NOT NULL,
        PRIMARY KEY (snapshot_version, canonical_name)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS snapshot_recipe_nutrition_overlay (
        snapshot_version TEXT NOT NULL REFERENCES data_snapshot(snapshot_version)
            ON DELETE CASCADE,
        source_srno TEXT NOT NULL,
        calories_per_serving DOUBLE PRECISION,
        protein_g_per_serving DOUBLE PRECISION,
        carbs_g_per_serving DOUBLE PRECISION,
        fat_g_per_serving DOUBLE PRECISION,
        quality_status TEXT NOT NULL,
        transform_version TEXT NOT NULL,
        updated_at TIMESTAMPTZ NOT NULL,
        PRIMARY KEY (snapshot_version, source_srno)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS nutrition_enrichment_job (
        job_id TEXT PRIMARY KEY,
        snapshot_version TEXT NOT NULL REFERENCES data_snapshot(snapshot_version)
            ON DELETE CASCADE,
        transform_version TEXT NOT NULL,
        canonical_name TEXT NOT NULL,
        status TEXT NOT NULL,
        lease_owner TEXT,
        lease_generation INTEGER NOT NULL DEFAULT 0,
        lease_expires_at TIMESTAMPTZ,
        attempt_count INTEGER NOT NULL DEFAULT 0,
        last_error TEXT,
        candidate_fdc_id TEXT,
        candidate_description TEXT,
        candidate_data_type TEXT,
        candidate_score DOUBLE PRECISION,
        candidate_nutrients_per_100g JSONB,
        created_at TIMESTAMPTZ NOT NULL,
        updated_at TIMESTAMPTZ NOT NULL,
        UNIQUE (snapshot_version, transform_version, canonical_name)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS provider_quota_ledger (
        provider_name TEXT PRIMARY KEY,
        used_units INTEGER NOT NULL DEFAULT 0,
        updated_at TIMESTAMPTZ NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS permitted_web_recipe_cache (
        cache_key TEXT PRIMARY KEY,
        normalized_query TEXT NOT NULL,
        title TEXT NOT NULL,
        source_url TEXT NOT NULL,
        ingredients JSONB NOT NULL,
        steps JSONB NOT NULL,
        servings INTEGER,
        prep_time_mins INTEGER,
        cook_time_mins INTEGER,
        permission_basis TEXT NOT NULL,
        parser_version TEXT NOT NULL,
        pricing_version TEXT NOT NULL,
        nutrition JSONB NOT NULL,
        fetched_at TIMESTAMPTZ NOT NULL,
        expires_at TIMESTAMPTZ NOT NULL
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_permitted_web_recipe_cache_query
        ON permitted_web_recipe_cache (normalized_query, expires_at)
    """,
)


def ensure_schema(connection: psycopg.Connection) -> None:
    with connection.cursor() as cursor:
        for statement in SCHEMA_STATEMENTS:
            cursor.execute(statement)

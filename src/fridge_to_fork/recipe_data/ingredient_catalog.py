"""Feature 8 Slice 4 — Provider for Feature 4's `Feature8CatalogPort` and cuisines."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any, Mapping

import psycopg
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict

from ..ingredient_search.contracts import (
    CatalogCandidate,
    CatalogReason,
    CatalogResponse,
    CatalogStatus,
    IngredientCatalogQuery,
    IngredientResolution,
    RoleAssignment,
    RoleReviewStatus,
)
from .errors import RecipeDataError, SnapshotStorageError
from .nutrition import (
    compute_recipe_nutrition_profiles,
    evaluate_preference_eligibility,
)
from .schema import ensure_schema


class CuisineOption(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    cuisine_id: str
    label: str
    recipe_count: int


class CuisineOptionsResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    snapshot_version: str | None
    cuisines: tuple[CuisineOption, ...] = ()
    available: bool = True


def list_eligible_cuisines(
    database_url: str,
    *,
    min_recipe_count: int = 5,
) -> CuisineOptionsResponse:
    cutoff = max(1, min_recipe_count)
    try:
        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    "SELECT snapshot_version FROM active_snapshot_pointer WHERE slot = 'active'"
                )
                active = cursor.fetchone()
                if active is None:
                    return CuisineOptionsResponse(
                        snapshot_version=None, cuisines=(), available=False
                    )
                snapshot_version = str(active["snapshot_version"])
                cursor.execute(
                    """
                    SELECT trim(cuisine) AS cuisine_name, COUNT(*) AS cnt
                    FROM snapshot_recipe
                    WHERE snapshot_version = %s
                      AND ingredient_matching_eligible = TRUE
                      AND trim(cuisine) <> ''
                    GROUP BY trim(cuisine)
                    HAVING COUNT(*) >= %s
                    ORDER BY trim(cuisine)
                    """,
                    (snapshot_version, cutoff),
                )
                rows = cursor.fetchall()
    except psycopg.Error:
        return CuisineOptionsResponse(
            snapshot_version=None, cuisines=(), available=False
        )

    return CuisineOptionsResponse(
        snapshot_version=snapshot_version,
        cuisines=tuple(
            CuisineOption(
                cuisine_id=row["cuisine_name"],
                label=row["cuisine_name"],
                recipe_count=int(row["cnt"]),
            )
            for row in rows
        ),
        available=True,
    )


def approve_ingredient_mapping(
    database_url: str,
    *,
    snapshot_version: str,
    canonical_name: str,
    reviewer: str,
    fdc_id: str | None = None,
    matched_description: str | None = None,
    data_type: str = "SR Legacy",
    nutrients_per_100g: Mapping[str, float] | None = None,
) -> None:
    """Write an immutable snapshot-bound approved mapping overlay and recompute recipes."""
    clean_name = canonical_name.strip().casefold()
    if not clean_name or not reviewer.strip():
        raise RecipeDataError("canonical_name and reviewer are required")

    now = datetime.now(UTC)
    try:
        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    SELECT transform_version
                    FROM data_snapshot
                    WHERE snapshot_version = %s
                    """,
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
                    SELECT fdc_id, matched_description, data_type, nutrients_per_100g
                    FROM snapshot_ingredient_nutrition
                    WHERE snapshot_version = %s AND lower(canonical_name) = %s
                    """,
                    (snapshot_version, clean_name),
                )
                base_row = cursor.fetchone()

                resolved_fdc = fdc_id or (base_row["fdc_id"] if base_row else "")
                resolved_desc = matched_description or (
                    base_row["matched_description"] if base_row else clean_name
                )
                resolved_type = (
                    base_row["data_type"]
                    if base_row and base_row["data_type"]
                    else data_type
                )
                resolved_nutrients: dict[str, Any] = dict(
                    (base_row["nutrients_per_100g"] if base_row else {}) or {}
                )
                if nutrients_per_100g:
                    resolved_nutrients.update(nutrients_per_100g)

                if not resolved_fdc:
                    raise RecipeDataError(
                        f"cannot approve mapping for '{clean_name}' without an fdc_id"
                    )

                cursor.execute(
                    """
                    INSERT INTO snapshot_ingredient_nutrition_overlay (
                        snapshot_version, canonical_name, fdc_id, matched_description,
                        data_type, nutrients_per_100g, mapping_review_status,
                        approved_by, transform_version, updated_at
                    ) VALUES (%s, %s, %s, %s, %s, %s::jsonb, 'approved', %s, %s, %s)
                    ON CONFLICT (snapshot_version, canonical_name) DO UPDATE SET
                        fdc_id = EXCLUDED.fdc_id,
                        matched_description = EXCLUDED.matched_description,
                        data_type = EXCLUDED.data_type,
                        nutrients_per_100g = EXCLUDED.nutrients_per_100g,
                        mapping_review_status = 'approved',
                        approved_by = EXCLUDED.approved_by,
                        transform_version = EXCLUDED.transform_version,
                        updated_at = EXCLUDED.updated_at
                    """,
                    (
                        snapshot_version,
                        clean_name,
                        resolved_fdc,
                        resolved_desc,
                        resolved_type,
                        json.dumps(resolved_nutrients),
                        reviewer.strip(),
                        transform_version,
                        now,
                    ),
                )

            profiles = compute_recipe_nutrition_profiles(connection, snapshot_version)
            with connection.cursor() as cursor:
                for srno, profile in profiles.items():
                    cursor.execute(
                        """
                        INSERT INTO snapshot_recipe_nutrition_overlay (
                            snapshot_version, source_srno, calories_per_serving,
                            protein_g_per_serving, carbs_g_per_serving, fat_g_per_serving,
                            quality_status, transform_version, updated_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (snapshot_version, source_srno) DO UPDATE SET
                            calories_per_serving = EXCLUDED.calories_per_serving,
                            protein_g_per_serving = EXCLUDED.protein_g_per_serving,
                            carbs_g_per_serving = EXCLUDED.carbs_g_per_serving,
                            fat_g_per_serving = EXCLUDED.fat_g_per_serving,
                            quality_status = EXCLUDED.quality_status,
                            transform_version = EXCLUDED.transform_version,
                            updated_at = EXCLUDED.updated_at
                        """,
                        (
                            snapshot_version,
                            srno,
                            profile.calories.value,
                            profile.protein_g.value,
                            profile.carbs_g.value,
                            profile.fat_g.value,
                            profile.calories.status.value,
                            transform_version,
                            now,
                        ),
                    )
            connection.commit()
    except psycopg.Error as exc:
        raise SnapshotStorageError("unable to approve ingredient mapping") from exc


class SnapshotIngredientCatalogProvider:
    """Authoritative Feature 8 implementation of Feature 4's `Feature8CatalogPort`."""

    def __init__(self, database_url: str) -> None:
        self._database_url = database_url

    def query_ingredient_candidates(
        self, query: IngredientCatalogQuery
    ) -> CatalogResponse:
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as connection:
                ensure_schema(connection)
                with connection.cursor(row_factory=dict_row) as cursor:
                    cursor.execute(
                        "SELECT snapshot_version FROM active_snapshot_pointer WHERE slot = 'active'"
                    )
                    active = cursor.fetchone()
                    if active is None:
                        return CatalogResponse(
                            status=CatalogStatus.UNAVAILABLE,
                            reason=CatalogReason.CATALOGUE_UNAVAILABLE,
                        )
                    snapshot_version = str(active["snapshot_version"])

                    if (
                        query.cuisine_snapshot_version is not None
                        and query.cuisine_snapshot_version != snapshot_version
                    ):
                        return CatalogResponse(
                            status=CatalogStatus.STALE,
                            reason=CatalogReason.STALE_CUISINE,
                            snapshot_version=snapshot_version,
                        )

                    cursor.execute(
                        """
                        SELECT source_srno, recipe_id, recipe_name,
                               translated_recipe_name, cuisine, diet
                        FROM snapshot_recipe
                        WHERE snapshot_version = %s
                          AND ingredient_matching_eligible = TRUE
                        ORDER BY length(source_srno), source_srno
                        """,
                        (snapshot_version,),
                    )
                    recipes = cursor.fetchall()

                    cursor.execute(
                        """
                        SELECT source_srno, canonical_ingredient, synonyms
                        FROM snapshot_ingredient_line
                        WHERE snapshot_version = %s
                        ORDER BY length(source_srno), source_srno, line_no
                        """,
                        (snapshot_version,),
                    )
                    line_rows = cursor.fetchall()

                    cursor.execute(
                        """
                        SELECT source_srno, canonical_name, role, review_status,
                               confidence, method, run_id
                        FROM snapshot_ingredient_role
                        WHERE snapshot_version = %s
                        """,
                        (snapshot_version,),
                    )
                    role_rows = cursor.fetchall()

                nutrition_by_srno = compute_recipe_nutrition_profiles(
                    connection, snapshot_version
                )
        except psycopg.Error:
            return CatalogResponse(
                status=CatalogStatus.UNAVAILABLE,
                reason=CatalogReason.CATALOGUE_UNAVAILABLE,
            )

        canonical_lookup: dict[str, tuple[str, str]] = {}
        lines_by_srno: dict[str, list[str]] = {}
        for row in line_rows:
            canonical = str(row["canonical_ingredient"]).strip()
            if not canonical:
                continue
            c_key = canonical.casefold()
            canonical_lookup.setdefault(
                c_key, (canonical, f"snapshot:{snapshot_version}:canonical")
            )
            lines_by_srno.setdefault(row["source_srno"], []).append(canonical)
            raw_syns = str(row["synonyms"] or "")
            for token in raw_syns.replace("|", ";").replace(",", ";").split(";"):
                s_clean = token.strip()
                if s_clean:
                    canonical_lookup.setdefault(
                        s_clean.casefold(),
                        (canonical, f"snapshot:{snapshot_version}:synonym"),
                    )

        recognized: list[IngredientResolution] = []
        unrecognized: list[str] = []
        seen_raw: set[str] = set()
        for raw_term in query.ingredient_names:
            cleaned = " ".join(raw_term.strip().split())
            norm = cleaned.casefold()
            if not norm or norm in seen_raw:
                continue
            seen_raw.add(norm)
            resolved = canonical_lookup.get(norm)
            if resolved is not None:
                recognized.append(
                    IngredientResolution(
                        raw_name=cleaned,
                        canonical_name=resolved[0],
                        provenance=resolved[1],
                    )
                )
            else:
                unrecognized.append(cleaned)

        if not recognized:
            return CatalogResponse(
                status=CatalogStatus.SUCCESS,
                snapshot_version=snapshot_version,
                recognized_ingredients=(),
                unrecognized_ingredients=tuple(unrecognized),
                candidates=(),
            )

        if query.cuisine_id is not None:
            wanted_cuisine = query.cuisine_id.strip().casefold()
            cuisine_recipes = [
                r
                for r in recipes
                if str(r["cuisine"]).strip().casefold() == wanted_cuisine
            ]
            if not cuisine_recipes:
                return CatalogResponse(
                    status=CatalogStatus.NO_MATCH,
                    reason=CatalogReason.CUISINE_NO_MATCH,
                    snapshot_version=snapshot_version,
                    recognized_ingredients=tuple(recognized),
                    unrecognized_ingredients=tuple(unrecognized),
                )
        else:
            cuisine_recipes = recipes

        stored_roles_by_srno: dict[str, dict[str, dict[str, Any]]] = {}
        for r_row in role_rows:
            stored_roles_by_srno.setdefault(r_row["source_srno"], {})[
                str(r_row["canonical_name"]).strip().casefold()
            ] = r_row

        recognized_keys = {item.canonical_name.casefold() for item in recognized}
        overlapping_before_prefs = 0
        candidates: list[CatalogCandidate] = []

        for recipe in cuisine_recipes:
            srno = recipe["source_srno"]
            recipe_ing_names = lines_by_srno.get(srno, [])
            if not recipe_ing_names:
                continue

            unique_ing: list[str] = []
            seen_ing: set[str] = set()
            for ing in recipe_ing_names:
                ik = ing.casefold()
                if ik not in seen_ing:
                    seen_ing.add(ik)
                    unique_ing.append(ing)

            if not (seen_ing & recognized_keys):
                continue
            overlapping_before_prefs += 1

            nutrition = nutrition_by_srno[srno]
            passes_strict, pref_evidence = evaluate_preference_eligibility(
                raw_diet=str(recipe["diet"]),
                nutrition=nutrition,
                preferences=query.preferences,
                snapshot_version=snapshot_version,
            )
            if not passes_strict:
                continue

            stored_for_recipe = stored_roles_by_srno.get(srno, {})
            role_assignments: list[RoleAssignment] = []
            for ing in unique_ing:
                saved = stored_for_recipe.get(ing.casefold())
                if saved is None:
                    role_assignments.append(
                        RoleAssignment(
                            canonical_ingredient=ing,
                            role=None,
                            review_status=RoleReviewStatus.PENDING_REVIEW,
                            confidence=None,
                            provenance=f"snapshot:{snapshot_version}:unclassified",
                        )
                    )
                else:
                    role_assignments.append(
                        RoleAssignment(
                            canonical_ingredient=ing,
                            role=saved["role"],
                            review_status=RoleReviewStatus(saved["review_status"]),
                            confidence=saved["confidence"],
                            provenance=(
                                f"snapshot:{snapshot_version}:"
                                f"{saved['method']}:{saved['run_id']}"
                            ),
                        )
                    )

            title = (
                str(recipe["translated_recipe_name"]).strip()
                or str(recipe["recipe_name"]).strip()
            )
            candidates.append(
                CatalogCandidate(
                    recipe_id=str(recipe["recipe_id"]),
                    source_srno=srno,
                    recipe_name=title,
                    snapshot_version=snapshot_version,
                    ingredient_roles=tuple(role_assignments),
                    preference_evidence=pref_evidence,
                    provenance=(f"snapshot:{snapshot_version}:srno:{srno}",),
                )
            )

        if not candidates:
            if overlapping_before_prefs > 0:
                return CatalogResponse(
                    status=CatalogStatus.NO_MATCH,
                    reason=CatalogReason.PREFERENCE_NO_MATCH,
                    snapshot_version=snapshot_version,
                    recognized_ingredients=tuple(recognized),
                    unrecognized_ingredients=tuple(unrecognized),
                )
            return CatalogResponse(
                status=CatalogStatus.NO_MATCH,
                reason=CatalogReason.NO_CANDIDATES,
                snapshot_version=snapshot_version,
                recognized_ingredients=tuple(recognized),
                unrecognized_ingredients=tuple(unrecognized),
            )

        return CatalogResponse(
            status=CatalogStatus.SUCCESS,
            snapshot_version=snapshot_version,
            recognized_ingredients=tuple(recognized),
            unrecognized_ingredients=tuple(unrecognized),
            candidates=tuple(candidates),
        )

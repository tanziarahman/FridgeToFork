"""Authoritative Feature 8 local recipe detail read model for Feature 7."""

from __future__ import annotations

import re

import psycopg
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict

from ..ingredient_search.contracts import IngredientRole, RoleReviewStatus
from .errors import SnapshotStorageError
from .nutrition import RecipeNutritionProfile, compute_recipe_nutrition_profiles
from .schema import ensure_schema


class DetailIngredientLine(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    line_no: int
    raw_text: str
    canonical_name: str
    quantity: float | None = None
    unit: str | None = None
    role: IngredientRole | None = None
    role_review_status: RoleReviewStatus = RoleReviewStatus.PENDING_REVIEW


class LocalRecipeDetailRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    snapshot_version: str
    recipe_id: str
    source_srno: str
    name: str
    cuisine: str | None = None
    course: str | None = None
    diet_label: str | None = None
    prep_time_mins: int | None = None
    cook_time_mins: int | None = None
    total_time_mins: int | None = None
    servings: int | None = None
    image_reference: str | None = None
    source_url: str | None = None
    ingredients: tuple[DetailIngredientLine, ...]
    steps: tuple[str, ...]
    nutrition: RecipeNutritionProfile


def _opt_positive_int(raw: str | int | None) -> int | None:
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    try:
        val = int(float(text))
        return val if val > 0 else None
    except ValueError:
        return None


def split_instruction_steps(raw_instructions: str) -> tuple[str, ...]:
    cleaned = raw_instructions.strip()
    if not cleaned:
        return ("Instructions unavailable.",)
    lines = [
        line.strip()
        for line in re.split(r"(?:\r?\n)+|(?<=[.!?])\s+(?=[A-Z0-9])", cleaned)
        if line.strip()
    ]
    return tuple(lines) if lines else (cleaned,)


def get_local_recipe_detail(
    database_url: str,
    *,
    snapshot_version: str,
    source_srno: str,
) -> LocalRecipeDetailRecord | None:
    try:
        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    SELECT source_srno, recipe_id, recipe_name,
                           translated_recipe_name, translated_ingredients,
                           ingredients_raw, prep_time_mins, cook_time_mins,
                           total_time_mins, servings, cuisine, course, diet,
                           instructions, translated_instructions, source_url
                    FROM snapshot_recipe
                    WHERE snapshot_version = %s AND source_srno = %s
                    """,
                    (snapshot_version, source_srno),
                )
                recipe = cursor.fetchone()
                if recipe is None:
                    return None

                cursor.execute(
                    """
                    SELECT line_no, raw_text, canonical_ingredient, quantity, unit
                    FROM snapshot_ingredient_line
                    WHERE snapshot_version = %s AND source_srno = %s
                    ORDER BY line_no
                    """,
                    (snapshot_version, source_srno),
                )
                line_rows = cursor.fetchall()

                cursor.execute(
                    """
                    SELECT canonical_name, role, review_status
                    FROM snapshot_ingredient_role
                    WHERE snapshot_version = %s AND source_srno = %s
                    """,
                    (snapshot_version, source_srno),
                )
                roles_by_key = {
                    str(r["canonical_name"]).strip().casefold(): r
                    for r in cursor.fetchall()
                }

            profiles = compute_recipe_nutrition_profiles(connection, snapshot_version)
    except psycopg.Error as exc:
        raise SnapshotStorageError("unable to load local recipe detail") from exc

    ingredients: list[DetailIngredientLine] = []
    if line_rows:
        for row in line_rows:
            cname = str(row["canonical_ingredient"]).strip()
            saved = roles_by_key.get(cname.casefold())
            role = (
                IngredientRole(saved["role"])
                if saved and saved["role"] is not None
                else None
            )
            r_status = (
                RoleReviewStatus(saved["review_status"])
                if saved
                else RoleReviewStatus.PENDING_REVIEW
            )
            unit_str = str(row["unit"] or "").strip() or None
            ingredients.append(
                DetailIngredientLine(
                    line_no=int(row["line_no"]),
                    raw_text=str(row["raw_text"]).strip() or cname,
                    canonical_name=cname,
                    quantity=row["quantity"],
                    unit=unit_str,
                    role=role,
                    role_review_status=r_status,
                )
            )
    else:
        raw_ing_text = (
            str(recipe["translated_ingredients"]).strip()
            or str(recipe["ingredients_raw"]).strip()
        )
        for idx, chunk in enumerate(
            [p.strip() for p in raw_ing_text.split(",") if p.strip()], start=1
        ):
            ingredients.append(
                DetailIngredientLine(
                    line_no=idx,
                    raw_text=chunk,
                    canonical_name=chunk.casefold(),
                )
            )

    instructions_text = (
        str(recipe["translated_instructions"]).strip()
        or str(recipe["instructions"]).strip()
    )
    title = (
        str(recipe["translated_recipe_name"]).strip()
        or str(recipe["recipe_name"]).strip()
    )
    src_url = str(recipe["source_url"]).strip()
    valid_url = src_url if src_url.startswith("https://") else None

    return LocalRecipeDetailRecord(
        snapshot_version=snapshot_version,
        recipe_id=str(recipe["recipe_id"]),
        source_srno=str(recipe["source_srno"]),
        name=title,
        cuisine=str(recipe["cuisine"]).strip() or None,
        course=str(recipe["course"]).strip() or None,
        diet_label=str(recipe["diet"]).strip() or None,
        prep_time_mins=_opt_positive_int(recipe["prep_time_mins"]),
        cook_time_mins=_opt_positive_int(recipe["cook_time_mins"]),
        total_time_mins=_opt_positive_int(recipe["total_time_mins"]),
        servings=_opt_positive_int(recipe["servings"]),
        image_reference=None,
        source_url=valid_url,
        ingredients=tuple(ingredients),
        steps=split_instruction_steps(instructions_text),
        nutrition=profiles[source_srno],
    )

"""Feature 8 Slice 3 — Deterministic local dish search and catalogue-backed similarity."""

from __future__ import annotations

import difflib
import re
from enum import StrEnum

import psycopg
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict

from ..ingredient_search.contracts import PreferenceCriteria, PreferenceEvidence
from .nutrition import (
    RecipeNutritionProfile,
    compute_recipe_nutrition_profiles,
    evaluate_preference_eligibility,
    soft_goal_sort_key,
)
from .schema import ensure_schema

PLAUSIBLE_SCORE_THRESHOLD: float = 0.78
WEAK_SCORE_THRESHOLD: float = 0.45


class DishSearchStatus(StrEnum):
    SUCCESS = "SUCCESS"
    NO_PLAUSIBLE_LOCAL_MATCH = "NO_PLAUSIBLE_LOCAL_MATCH"
    PREFERENCE_NO_MATCH = "PREFERENCE_NO_MATCH"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    UNAVAILABLE = "UNAVAILABLE"


class DishMatchTier(StrEnum):
    PLAUSIBLE = "PLAUSIBLE"
    WEAK = "WEAK"
    NONE = "NONE"


class LocalDishCandidate(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    recipe_id: str
    source_srno: str
    recipe_name: str
    cuisine: str
    diet_raw: str
    prep_time_mins: int | None = None
    cook_time_mins: int | None = None
    total_time_mins: int | None = None
    servings: int | None = None
    snapshot_version: str
    match_score: float
    match_tier: DishMatchTier
    nutrition: RecipeNutritionProfile
    preference_evidence: tuple[PreferenceEvidence, ...] = ()
    source_url: str = ""


class LocalDishSearchResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    status: DishSearchStatus
    match_tier: DishMatchTier = DishMatchTier.NONE
    snapshot_version: str | None = None
    had_plausible_local_dish: bool = False
    candidates: tuple[LocalDishCandidate, ...] = ()
    near_misses: tuple[LocalDishCandidate, ...] = ()
    lowest_verified_relaxation_calories: int | None = None


def _normalize_title(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\s]+", " ", text.casefold())
    cleaned = re.sub(r"\brecipe\b", " ", cleaned)
    return " ".join(cleaned.split())


def _parse_optional_int(raw: str) -> int | None:
    text = str(raw or "").strip()
    if not text:
        return None
    try:
        val = int(float(text))
        return val if val >= 0 else None
    except ValueError:
        return None


def score_dish_title(query: str, title: str) -> float:
    nq = _normalize_title(query)
    nt = _normalize_title(title)
    if not nq or not nt:
        return 0.0
    if nq == nt:
        return 1.0
    q_tokens = set(nq.split())
    t_tokens = set(nt.split())
    if nq in nt and q_tokens <= t_tokens:
        return 0.92
    if q_tokens and q_tokens <= t_tokens:
        return 0.86
    overlap = len(q_tokens & t_tokens) / max(1, len(q_tokens | t_tokens))
    seq_ratio = difflib.SequenceMatcher(None, nq, nt).ratio()
    return round(max(seq_ratio, overlap * 0.85 + seq_ratio * 0.15), 4)


def search_local_dishes(
    database_url: str,
    dish_query: str,
    *,
    preferences: PreferenceCriteria | None = None,
) -> LocalDishSearchResponse:
    cleaned = " ".join(dish_query.strip().split())
    if not cleaned or len(cleaned) > 160:
        return LocalDishSearchResponse(status=DishSearchStatus.VALIDATION_ERROR)

    prefs = preferences or PreferenceCriteria()
    try:
        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    "SELECT snapshot_version FROM active_snapshot_pointer WHERE slot = 'active'"
                )
                active = cursor.fetchone()
                if active is None:
                    return LocalDishSearchResponse(status=DishSearchStatus.UNAVAILABLE)
                snapshot_version = str(active["snapshot_version"])

                cursor.execute(
                    """
                    SELECT source_srno, recipe_id, recipe_name, translated_recipe_name,
                           cuisine, diet, prep_time_mins, cook_time_mins,
                           total_time_mins, servings, source_url
                    FROM snapshot_recipe
                    WHERE snapshot_version = %s
                    ORDER BY length(source_srno), source_srno
                    """,
                    (snapshot_version,),
                )
                rows = cursor.fetchall()

            nutrition_by_srno = compute_recipe_nutrition_profiles(
                connection, snapshot_version
            )
    except psycopg.Error:
        return LocalDishSearchResponse(status=DishSearchStatus.UNAVAILABLE)

    plausible_all: list[tuple[float, dict[str, str]]] = []
    weak_all: list[tuple[float, dict[str, str]]] = []

    for row in rows:
        title = (
            str(row["translated_recipe_name"]).strip()
            or str(row["recipe_name"]).strip()
        )
        raw_title = str(row["recipe_name"]).strip()
        score = max(score_dish_title(cleaned, title), score_dish_title(cleaned, raw_title))
        if score >= PLAUSIBLE_SCORE_THRESHOLD:
            plausible_all.append((score, row))
        elif score >= WEAK_SCORE_THRESHOLD:
            weak_all.append((score, row))

    had_plausible = len(plausible_all) > 0
    plausible_passing: list[tuple[tuple[float, int, float, int, str], LocalDishCandidate]] = []
    relaxation_cal_candidates: list[int] = []

    for score, row in plausible_all:
        srno = row["source_srno"]
        nut = nutrition_by_srno[srno]
        passes, evidence = evaluate_preference_eligibility(
            raw_diet=str(row["diet"]),
            nutrition=nut,
            preferences=prefs,
            snapshot_version=snapshot_version,
        )
        cand = _build_dish_candidate(
            row, snapshot_version, score, DishMatchTier.PLAUSIBLE, nut, evidence
        )
        if passes:
            g_rank, g_val = soft_goal_sort_key(nut, prefs.nutrition_goal)
            plausible_passing.append(
                ((-score, g_rank, g_val, len(srno), srno), cand)
            )
        else:
            # Check if candidate satisfies diet filter & has KNOWN calories for F3-D10 relaxation
            diet_only_ok, _ = evaluate_preference_eligibility(
                raw_diet=str(row["diet"]),
                nutrition=nut,
                preferences=PreferenceCriteria(diet=prefs.diet),
                snapshot_version=snapshot_version,
            )
            if (
                diet_only_ok
                and nut.hard_match_eligible
                and nut.calories.value is not None
            ):
                relaxation_cal_candidates.append(int(round(nut.calories.value + 0.4999)))

    weak_candidates: list[LocalDishCandidate] = []
    weak_all.sort(key=lambda item: (-item[0], len(item[1]["source_srno"]), item[1]["source_srno"]))
    for score, row in weak_all[:5]:
        srno = row["source_srno"]
        nut = nutrition_by_srno[srno]
        passes, evidence = evaluate_preference_eligibility(
            raw_diet=str(row["diet"]),
            nutrition=nut,
            preferences=prefs,
            snapshot_version=snapshot_version,
        )
        if passes:
            weak_candidates.append(
                _build_dish_candidate(
                    row, snapshot_version, score, DishMatchTier.WEAK, nut, evidence
                )
            )

    if plausible_passing:
        plausible_passing.sort(key=lambda item: item[0])
        return LocalDishSearchResponse(
            status=DishSearchStatus.SUCCESS,
            match_tier=DishMatchTier.PLAUSIBLE,
            snapshot_version=snapshot_version,
            had_plausible_local_dish=True,
            candidates=tuple(item[1] for item in plausible_passing),
            near_misses=tuple(weak_candidates),
        )

    if had_plausible:
        return LocalDishSearchResponse(
            status=DishSearchStatus.PREFERENCE_NO_MATCH,
            match_tier=DishMatchTier.PLAUSIBLE,
            snapshot_version=snapshot_version,
            had_plausible_local_dish=True,
            candidates=(),
            near_misses=tuple(weak_candidates),
            lowest_verified_relaxation_calories=(
                min(relaxation_cal_candidates) if relaxation_cal_candidates else None
            ),
        )

    return LocalDishSearchResponse(
        status=DishSearchStatus.NO_PLAUSIBLE_LOCAL_MATCH,
        match_tier=DishMatchTier.WEAK if weak_candidates else DishMatchTier.NONE,
        snapshot_version=snapshot_version,
        had_plausible_local_dish=False,
        candidates=(),
        near_misses=tuple(weak_candidates),
    )


def find_similar_local_dishes(
    database_url: str,
    dish_query: str,
    *,
    limit: int = 3,
) -> tuple[LocalDishCandidate, ...]:
    """Return catalogue-backed similar dishes only — never invents non-snapshot items."""
    cleaned = _normalize_title(dish_query)
    if not cleaned:
        return ()
    query_tokens = {tok for tok in cleaned.split() if len(tok) >= 3}

    with psycopg.connect(database_url, connect_timeout=5) as connection:
        ensure_schema(connection)
        with connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                "SELECT snapshot_version FROM active_snapshot_pointer WHERE slot = 'active'"
            )
            active = cursor.fetchone()
            if active is None:
                return ()
            snapshot_version = str(active["snapshot_version"])
            cursor.execute(
                """
                SELECT source_srno, recipe_id, recipe_name, translated_recipe_name,
                       cuisine, diet, prep_time_mins, cook_time_mins,
                       total_time_mins, servings, source_url
                FROM snapshot_recipe
                WHERE snapshot_version = %s
                ORDER BY length(source_srno), source_srno
                """,
                (snapshot_version,),
            )
            rows = cursor.fetchall()
        nutrition_by_srno = compute_recipe_nutrition_profiles(
            connection, snapshot_version
        )

    scored: list[tuple[float, dict[str, str]]] = []
    for row in rows:
        title = (
            str(row["translated_recipe_name"]).strip()
            or str(row["recipe_name"]).strip()
        )
        nt = _normalize_title(title)
        title_tokens = set(nt.split())
        token_hit = 1.0 if (query_tokens & title_tokens) else 0.0
        sim = max(score_dish_title(cleaned, title), token_hit * 0.55)
        if sim >= 0.35:
            scored.append((sim, row))

    scored.sort(
        key=lambda item: (-item[0], len(item[1]["source_srno"]), item[1]["source_srno"])
    )
    results: list[LocalDishCandidate] = []
    for sim, row in scored[: max(1, limit)]:
        srno = row["source_srno"]
        results.append(
            _build_dish_candidate(
                row,
                snapshot_version,
                sim,
                DishMatchTier.WEAK,
                nutrition_by_srno[srno],
                (),
            )
        )
    return tuple(results)


def _build_dish_candidate(
    row: dict[str, str],
    snapshot_version: str,
    score: float,
    tier: DishMatchTier,
    nutrition: RecipeNutritionProfile,
    evidence: tuple[PreferenceEvidence, ...],
) -> LocalDishCandidate:
    title = (
        str(row["translated_recipe_name"]).strip()
        or str(row["recipe_name"]).strip()
    )
    servings_int = int(row["servings"]) if row.get("servings") is not None else None
    if servings_int is not None and servings_int <= 0:
        servings_int = None
    return LocalDishCandidate(
        recipe_id=str(row["recipe_id"]),
        source_srno=str(row["source_srno"]),
        recipe_name=title,
        cuisine=str(row["cuisine"]).strip(),
        diet_raw=str(row["diet"]).strip(),
        prep_time_mins=_parse_optional_int(row["prep_time_mins"]),
        cook_time_mins=_parse_optional_int(row["cook_time_mins"]),
        total_time_mins=_parse_optional_int(row["total_time_mins"]),
        servings=servings_int,
        snapshot_version=snapshot_version,
        match_score=score,
        match_tier=tier,
        nutrition=nutrition,
        preference_evidence=evidence,
        source_url=str(row["source_url"]).strip(),
    )

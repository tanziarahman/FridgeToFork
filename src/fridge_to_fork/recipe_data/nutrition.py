"""Feature 8 nutrition quality gate, verified diet rules, and explicit nutrition search."""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Any, Mapping, Sequence

import psycopg
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict

from ..ingredient_search.contracts import (
    DietPreference,
    NutritionGoal,
    PreferenceCriteria,
    PreferenceEvidence,
    PreferenceKey,
    PreferenceMatch,
    PreferenceValueStatus,
)
from .errors import SnapshotStorageError
from .schema import ensure_schema

_VEGETARIAN_LABELS = frozenset(
    {
        "vegetarian",
        "high protein vegetarian",
        "diabetic friendly",
        "no onion no garlic (sattvic)",
        "gluten free",
        "sugar free diet",
    }
)
_STRICT_VEGETARIAN_ONLY = frozenset(
    {
        "vegetarian",
        "high protein vegetarian",
        "no onion no garlic (sattvic)",
    }
)
_NON_VEGETARIAN_LABELS = frozenset(
    {
        "non vegeterian",
        "non-vegetarian",
        "non vegetarian",
        "high protein non vegetarian",
    }
)


class NutrientValue(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    value: float | None = None
    unit: str
    status: PreferenceValueStatus
    provenance: str


class RecipeNutritionProfile(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    calories: NutrientValue
    protein_g: NutrientValue
    carbs_g: NutrientValue
    fat_g: NutrientValue
    hard_match_eligible: bool
    disqualification_reasons: tuple[str, ...] = ()


class NutritionParseStatus(StrEnum):
    NONE = "NONE"
    PARSED = "PARSED"
    AMBIGUOUS = "AMBIGUOUS"


class ParsedNutritionRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    status: NutritionParseStatus
    min_calories: float | None = None
    max_calories: float | None = None
    min_protein_g: float | None = None
    max_carbs_g: float | None = None
    max_fat_g: float | None = None
    goal: NutritionGoal | None = None
    clarification_prompt: str | None = None


class NutritionSearchCandidate(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    source_srno: str
    recipe_name: str
    snapshot_version: str
    nutrition: RecipeNutritionProfile
    failed_conditions: tuple[str, ...] = ()


class ExplicitNutritionEvaluation(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    snapshot_version: str
    hard_matches: tuple[NutritionSearchCandidate, ...] = ()
    near_misses: tuple[NutritionSearchCandidate, ...] = ()


def classify_verified_diet(raw_diet: str) -> DietPreference | None:
    normalized = " ".join(raw_diet.strip().casefold().split())
    if normalized in _STRICT_VEGETARIAN_ONLY:
        return DietPreference.VEGETARIAN
    if normalized in _NON_VEGETARIAN_LABELS:
        return DietPreference.NON_VEGETARIAN
    return None


def compute_recipe_nutrition_profiles(
    connection: psycopg.Connection,
    snapshot_version: str,
) -> dict[str, RecipeNutritionProfile]:
    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT source_srno, servings
            FROM snapshot_recipe
            WHERE snapshot_version = %s
            """,
            (snapshot_version,),
        )
        recipes = {row["source_srno"]: int(row["servings"]) for row in cursor.fetchall()}

        cursor.execute(
            """
            SELECT source_srno, calories_per_serving, calories_complete, macro_check
            FROM snapshot_recipe_nutrition
            WHERE snapshot_version = %s
            """,
            (snapshot_version,),
        )
        base_recipe_nut = {row["source_srno"]: row for row in cursor.fetchall()}

        cursor.execute(
            """
            SELECT source_srno, canonical_ingredient, grams_estimate, conversion_status
            FROM snapshot_ingredient_line
            WHERE snapshot_version = %s
            ORDER BY length(source_srno), source_srno, line_no
            """,
            (snapshot_version,),
        )
        lines_by_srno: dict[str, list[dict[str, Any]]] = {}
        for row in cursor.fetchall():
            lines_by_srno.setdefault(row["source_srno"], []).append(row)

        cursor.execute(
            """
            SELECT canonical_name, nutrients_per_100g, mapping_review_status
            FROM snapshot_ingredient_nutrition
            WHERE snapshot_version = %s
            """,
            (snapshot_version,),
        )
        ing_nut: dict[str, dict[str, Any]] = {
            row["canonical_name"].strip().casefold(): {
                "nutrients_per_100g": row["nutrients_per_100g"] or {},
                "status": row["mapping_review_status"],
                "provenance": f"snapshot:{snapshot_version}:base",
            }
            for row in cursor.fetchall()
        }

        cursor.execute(
            """
            SELECT canonical_name, nutrients_per_100g, mapping_review_status
            FROM snapshot_ingredient_nutrition_overlay
            WHERE snapshot_version = %s
            """,
            (snapshot_version,),
        )
        for row in cursor.fetchall():
            ing_nut[row["canonical_name"].strip().casefold()] = {
                "nutrients_per_100g": row["nutrients_per_100g"] or {},
                "status": row["mapping_review_status"],
                "provenance": f"snapshot:{snapshot_version}:overlay",
            }

    profiles: dict[str, RecipeNutritionProfile] = {}
    for srno, servings in recipes.items():
        lines = lines_by_srno.get(srno, [])
        base_row = base_recipe_nut.get(srno)
        reasons: list[str] = []

        if servings <= 0:
            reasons.append("invalid servings")
        if not lines:
            reasons.append("missing ingredient lines")
        if base_row is None:
            reasons.append("missing recipe nutrition review metadata")
        else:
            macro_check = str(base_row["macro_check"] or "").strip().casefold()
            if macro_check and macro_check != "ok":
                reasons.append(
                    f"unresolved recipe review flag (macro_check: {macro_check})"
                )

        totals = {"kcal": 0.0, "protein": 0.0, "carbs": 0.0, "fat": 0.0}
        present_counts = {"kcal": 0, "protein": 0, "carbs": 0, "fat": 0}

        for line in lines:
            conv = str(line["conversion_status"]).strip().casefold()
            grams = line["grams_estimate"]
            cname = str(line["canonical_ingredient"]).strip().casefold()
            if conv not in {"ok", "converted"} or grams is None or grams <= 0 or grams > 5000:
                reasons.append(f"unverified weight for '{cname}'")
                continue
            mapping = ing_nut.get(cname)
            if mapping is None:
                reasons.append(f"unverified mapping for '{cname}'")
                continue
            m_status = str(mapping["status"]).strip().casefold()
            is_zero_rule = m_status == "rule" and cname == "water"
            if m_status != "approved" and not is_zero_rule:
                reasons.append(f"unverified mapping for '{cname}'")
                continue

            nut = mapping["nutrients_per_100g"]
            factor = float(grams) / 100.0
            for key, field in (
                ("kcal", "kcal_per_100g"),
                ("protein", "protein_g_per_100g"),
                ("carbs", "carbs_g_per_100g"),
                ("fat", "fat_g_per_100g"),
            ):
                raw_val = nut.get(field)
                if raw_val not in (None, ""):
                    try:
                        totals[key] += float(raw_val) * factor
                        present_counts[key] += 1
                    except (TypeError, ValueError):
                        pass
                elif is_zero_rule:
                    present_counts[key] += 1

        unique_reasons = tuple(dict.fromkeys(reasons))
        hard_eligible = (
            len(unique_reasons) == 0
            and len(lines) > 0
            and present_counts["kcal"] == len(lines)
        )

        if hard_eligible:
            kcal_val = round(totals["kcal"] / servings, 2)
            kcal_nutrient = NutrientValue(
                value=kcal_val,
                unit="kcal",
                status=PreferenceValueStatus.KNOWN,
                provenance=f"snapshot:{snapshot_version}:verified",
            )
        elif (
            base_row is not None
            and base_row["calories_per_serving"] is not None
            and servings > 0
        ):
            kcal_nutrient = NutrientValue(
                value=round(float(base_row["calories_per_serving"]), 2),
                unit="kcal",
                status=PreferenceValueStatus.ESTIMATED,
                provenance=f"snapshot:{snapshot_version}:candidate-estimate",
            )
        elif len(lines) > 0 and present_counts["kcal"] > 0 and servings > 0:
            kcal_nutrient = NutrientValue(
                value=round(totals["kcal"] / servings, 2),
                unit="kcal",
                status=PreferenceValueStatus.ESTIMATED,
                provenance=f"snapshot:{snapshot_version}:partial-estimate",
            )
        else:
            kcal_nutrient = NutrientValue(
                value=None,
                unit="kcal",
                status=PreferenceValueStatus.UNAVAILABLE,
                provenance=f"snapshot:{snapshot_version}:unavailable",
            )

        macro_nutrients: dict[str, NutrientValue] = {}
        for key, unit in (("protein", "g"), ("carbs", "g"), ("fat", "g")):
            if len(lines) > 0 and present_counts[key] == len(lines) and len(unique_reasons) == 0:
                macro_nutrients[key] = NutrientValue(
                    value=round(totals[key] / servings, 2),
                    unit=unit,
                    status=PreferenceValueStatus.KNOWN,
                    provenance=f"snapshot:{snapshot_version}:verified",
                )
            elif len(lines) > 0 and present_counts[key] > 0 and servings > 0:
                macro_nutrients[key] = NutrientValue(
                    value=round(totals[key] / servings, 2),
                    unit=unit,
                    status=PreferenceValueStatus.ESTIMATED,
                    provenance=f"snapshot:{snapshot_version}:partial-estimate",
                )
            else:
                macro_nutrients[key] = NutrientValue(
                    value=None,
                    unit=unit,
                    status=PreferenceValueStatus.UNAVAILABLE,
                    provenance=f"snapshot:{snapshot_version}:unavailable",
                )

        profiles[srno] = RecipeNutritionProfile(
            calories=kcal_nutrient,
            protein_g=macro_nutrients["protein"],
            carbs_g=macro_nutrients["carbs"],
            fat_g=macro_nutrients["fat"],
            hard_match_eligible=hard_eligible,
            disqualification_reasons=unique_reasons,
        )

    return profiles


def evaluate_preference_eligibility(
    *,
    raw_diet: str,
    nutrition: RecipeNutritionProfile,
    preferences: PreferenceCriteria,
    snapshot_version: str,
) -> tuple[bool, tuple[PreferenceEvidence, ...]]:
    evidences: list[PreferenceEvidence] = []
    passes_strict = True

    verified_diet = classify_verified_diet(raw_diet)
    if preferences.diet is not DietPreference.ANY:
        if verified_diet is None:
            passes_strict = False
            evidences.append(
                PreferenceEvidence(
                    preference=PreferenceKey.DIET,
                    match=PreferenceMatch.UNKNOWN,
                    value_status=PreferenceValueStatus.UNAVAILABLE,
                    provenance=f"snapshot:{snapshot_version}:diet-unverified",
                )
            )
        elif verified_diet is preferences.diet:
            evidences.append(
                PreferenceEvidence(
                    preference=PreferenceKey.DIET,
                    match=PreferenceMatch.MATCH,
                    value_status=PreferenceValueStatus.KNOWN,
                    provenance=f"snapshot:{snapshot_version}:diet-verified",
                )
            )
        else:
            passes_strict = False
            evidences.append(
                PreferenceEvidence(
                    preference=PreferenceKey.DIET,
                    match=PreferenceMatch.NO_MATCH,
                    value_status=PreferenceValueStatus.KNOWN,
                    provenance=f"snapshot:{snapshot_version}:diet-verified",
                )
            )

    if preferences.max_calories_per_serving is not None:
        cal = nutrition.calories
        if (
            cal.status is PreferenceValueStatus.KNOWN
            and cal.value is not None
            and nutrition.hard_match_eligible
        ):
            if cal.value <= float(preferences.max_calories_per_serving):
                evidences.append(
                    PreferenceEvidence(
                        preference=PreferenceKey.MAX_CALORIES_PER_SERVING,
                        match=PreferenceMatch.MATCH,
                        value_status=PreferenceValueStatus.KNOWN,
                        provenance=cal.provenance,
                    )
                )
            else:
                passes_strict = False
                evidences.append(
                    PreferenceEvidence(
                        preference=PreferenceKey.MAX_CALORIES_PER_SERVING,
                        match=PreferenceMatch.NO_MATCH,
                        value_status=PreferenceValueStatus.KNOWN,
                        provenance=cal.provenance,
                    )
                )
        elif cal.status is PreferenceValueStatus.ESTIMATED:
            # F3-D23: estimated calories NEVER count as meeting a strict calorie limit
            passes_strict = False
            evidences.append(
                PreferenceEvidence(
                    preference=PreferenceKey.MAX_CALORIES_PER_SERVING,
                    match=PreferenceMatch.UNKNOWN,
                    value_status=PreferenceValueStatus.ESTIMATED,
                    provenance=cal.provenance,
                )
            )
        else:
            passes_strict = False
            evidences.append(
                PreferenceEvidence(
                    preference=PreferenceKey.MAX_CALORIES_PER_SERVING,
                    match=PreferenceMatch.UNKNOWN,
                    value_status=PreferenceValueStatus.UNAVAILABLE,
                    provenance=cal.provenance,
                )
            )

    if preferences.nutrition_goal is not None:
        goal_nutrient = _goal_nutrient(nutrition, preferences.nutrition_goal)
        if goal_nutrient.status is PreferenceValueStatus.KNOWN and goal_nutrient.value is not None:
            evidences.append(
                PreferenceEvidence(
                    preference=PreferenceKey.NUTRITION_GOAL,
                    match=PreferenceMatch.MATCH,
                    value_status=PreferenceValueStatus.KNOWN,
                    provenance=goal_nutrient.provenance,
                )
            )
        else:
            evidences.append(
                PreferenceEvidence(
                    preference=PreferenceKey.NUTRITION_GOAL,
                    match=PreferenceMatch.UNKNOWN,
                    value_status=goal_nutrient.status,
                    provenance=goal_nutrient.provenance,
                )
            )

    return passes_strict, tuple(evidences)


def _goal_nutrient(
    nutrition: RecipeNutritionProfile, goal: NutritionGoal
) -> NutrientValue:
    if goal is NutritionGoal.HIGH_PROTEIN:
        return nutrition.protein_g
    if goal is NutritionGoal.LOW_CARB:
        return nutrition.carbs_g
    return nutrition.fat_g


def soft_goal_sort_key(
    nutrition: RecipeNutritionProfile, goal: NutritionGoal | None
) -> tuple[int, float]:
    if goal is None:
        return (0, 0.0)
    target = _goal_nutrient(nutrition, goal)
    if target.status is not PreferenceValueStatus.KNOWN or target.value is None:
        return (1, 0.0)
    if goal is NutritionGoal.HIGH_PROTEIN:
        return (0, -target.value)
    return (0, target.value)


_AMBIGUOUS_PATTERNS = re.compile(
    r"\b(around|about|roughly|approx(?:imately)?|ish|near)\s+\d+",
    re.IGNORECASE,
)


def parse_nutrition_request(text: str) -> ParsedNutritionRequest:
    cleaned = " ".join(text.strip().split())
    if not cleaned:
        return ParsedNutritionRequest(status=NutritionParseStatus.NONE)

    if _AMBIGUOUS_PATTERNS.search(cleaned):
        return ParsedNutritionRequest(
            status=NutritionParseStatus.AMBIGUOUS,
            clarification_prompt=(
                "Please specify an exact upper limit, lower limit, or range "
                "(for example: 'under 400 calories' or 'between 300 and 500 calories')."
            ),
        )

    lower = cleaned.casefold()
    min_cal: float | None = None
    max_cal: float | None = None
    min_prot: float | None = None
    goal: NutritionGoal | None = None

    range_match = re.search(
        r"\bbetween\s+(\d+(?:\.\d+)?)\s+and\s+(\d+(?:\.\d+)?)\s*(?:kcal|calories?)",
        lower,
    )
    if range_match:
        low_v = float(range_match.group(1))
        high_v = float(range_match.group(2))
        min_cal, max_cal = min(low_v, high_v), max(low_v, high_v)
    else:
        under_match = re.search(
            r"\b(?:under|below|at most|max(?:imum)?|less than|<=)\s+(\d+(?:\.\d+)?)\s*(?:kcal|calories?)",
            lower,
        )
        if under_match:
            max_cal = float(under_match.group(1))
        over_match = re.search(
            r"\b(?:over|above|at least|min(?:imum)?|more than|>=)\s+(\d+(?:\.\d+)?)\s*(?:kcal|calories?)",
            lower,
        )
        if over_match:
            min_cal = float(over_match.group(1))

    prot_match = re.search(
        r"\b(?:at least|min(?:imum)?|over|>=)\s+(\d+(?:\.\d+)?)\s*g?\s*protein\b",
        lower,
    )
    if prot_match:
        min_prot = float(prot_match.group(1))

    if "high protein" in lower or "high-protein" in lower:
        goal = NutritionGoal.HIGH_PROTEIN
    elif "low carb" in lower or "low-carb" in lower:
        goal = NutritionGoal.LOW_CARB
    elif "low fat" in lower or "low-fat" in lower:
        goal = NutritionGoal.LOW_FAT

    if all(v is None for v in (min_cal, max_cal, min_prot, goal)):
        return ParsedNutritionRequest(status=NutritionParseStatus.NONE)

    return ParsedNutritionRequest(
        status=NutritionParseStatus.PARSED,
        min_calories=min_cal,
        max_calories=max_cal,
        min_protein_g=min_prot,
        goal=goal,
    )


def evaluate_explicit_nutrition_search(
    database_url: str,
    parsed: ParsedNutritionRequest,
) -> ExplicitNutritionEvaluation:
    if parsed.status is not NutritionParseStatus.PARSED:
        raise ValueError("evaluate_explicit_nutrition_search requires a PARSED request")

    try:
        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    "SELECT snapshot_version FROM active_snapshot_pointer WHERE slot = 'active'"
                )
                active = cursor.fetchone()
                if active is None:
                    raise SnapshotStorageError("no active snapshot is promoted")
                snapshot_version = str(active["snapshot_version"])

                cursor.execute(
                    """
                    SELECT source_srno, translated_recipe_name, recipe_name
                    FROM snapshot_recipe
                    WHERE snapshot_version = %s AND ingredient_matching_eligible = TRUE
                    ORDER BY length(source_srno), source_srno
                    """,
                    (snapshot_version,),
                )
                recipes = cursor.fetchall()

            profiles = compute_recipe_nutrition_profiles(connection, snapshot_version)
    except psycopg.Error as exc:
        raise SnapshotStorageError("unable to evaluate nutrition search") from exc

    hard_matches: list[tuple[tuple[int, float, str], NutritionSearchCandidate]] = []
    near_misses: list[tuple[float, NutritionSearchCandidate]] = []

    for row in recipes:
        srno = row["source_srno"]
        name = row["translated_recipe_name"].strip() or row["recipe_name"].strip()
        profile = profiles[srno]
        failures: list[str] = []
        distance = 0.0

        has_numeric_limit = any(
            v is not None
            for v in (parsed.min_calories, parsed.max_calories, parsed.min_protein_g)
        )
        if has_numeric_limit and not profile.hard_match_eligible:
            failures.extend(
                profile.disqualification_reasons
                or ("nutrition quality gate not met",)
            )
            distance += 500.0

        if parsed.max_calories is not None:
            if profile.calories.value is None:
                failures.append(f"calories unavailable (requires <= {parsed.max_calories:g} kcal)")
                distance += 1000.0
            elif profile.calories.value > parsed.max_calories:
                failures.append(
                    f"calories {profile.calories.value:g} kcal exceeds max {parsed.max_calories:g} kcal"
                )
                distance += profile.calories.value - parsed.max_calories

        if parsed.min_calories is not None:
            if profile.calories.value is None:
                failures.append(f"calories unavailable (requires >= {parsed.min_calories:g} kcal)")
                distance += 1000.0
            elif profile.calories.value < parsed.min_calories:
                failures.append(
                    f"calories {profile.calories.value:g} kcal below min {parsed.min_calories:g} kcal"
                )
                distance += parsed.min_calories - profile.calories.value

        if parsed.min_protein_g is not None:
            if (
                profile.protein_g.status is not PreferenceValueStatus.KNOWN
                or profile.protein_g.value is None
            ):
                failures.append(
                    f"verified protein unavailable (requires >= {parsed.min_protein_g:g} g)"
                )
                distance += 500.0
            elif profile.protein_g.value < parsed.min_protein_g:
                failures.append(
                    f"protein {profile.protein_g.value:g} g below min {parsed.min_protein_g:g} g"
                )
                distance += parsed.min_protein_g - profile.protein_g.value

        candidate = NutritionSearchCandidate(
            source_srno=srno,
            recipe_name=name,
            snapshot_version=snapshot_version,
            nutrition=profile,
            failed_conditions=tuple(failures),
        )
        if not failures:
            g_rank, g_val = soft_goal_sort_key(profile, parsed.goal)
            hard_matches.append(((g_rank, g_val, srno), candidate))
        else:
            near_misses.append((distance, candidate))

    hard_matches.sort(key=lambda item: item[0])
    near_misses.sort(key=lambda item: (item[0], item[1].source_srno))

    return ExplicitNutritionEvaluation(
        snapshot_version=snapshot_version,
        hard_matches=tuple(item[1] for item in hard_matches),
        near_misses=tuple(item[1] for item in near_misses[:5]),
    )

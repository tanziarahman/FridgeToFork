"""Offline Feature 8/9 data-prep runner, review workflow, and role read helpers."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Sequence

import psycopg
from psycopg.rows import dict_row

from ..ingredient_roles.classifier import ClassifierProviderError, RoleClassifierPort
from ..ingredient_roles.contracts import (
    MAX_MALFORMED_RETRIES,
    ClassificationMethod,
    ClassificationRunSummary,
    ClassifierInput,
    DryRunSummary,
    EvaluatedIngredientLabel,
    ReviewDecision,
    ReviewDecisionAction,
    SavedIngredientRole,
    compute_role_cache_key,
    normalize_for_cache,
)
from ..ingredient_roles.validation import evaluate_classifier_output
from ..ingredient_search.contracts import IngredientRole, RoleReviewStatus
from .errors import RecipeDataError, SnapshotStorageError
from .schema import ensure_schema


class RoleClassificationError(RecipeDataError):
    """Raised when an offline role classification or review step is invalid."""


@dataclass(frozen=True)
class ClassificationRunRequest:
    snapshot_version: str
    classifier_version: str
    report_root: Path
    batch_size: int = 50


@dataclass(frozen=True)
class _EligibleRecipe:
    source_srno: str
    dish_name: str
    canonical_ingredients: tuple[str, ...]
    cache_key: str


def _load_eligible_recipes(
    connection: psycopg.Connection,
    snapshot_version: str,
    classifier_version: str,
) -> list[_EligibleRecipe]:
    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            "SELECT snapshot_version FROM data_snapshot WHERE snapshot_version = %s",
            (snapshot_version,),
        )
        if cursor.fetchone() is None:
            raise RoleClassificationError(
                f"snapshot '{snapshot_version}' does not exist in staging storage"
            )

        cursor.execute(
            """
            SELECT source_srno, translated_recipe_name, recipe_name
            FROM snapshot_recipe
            WHERE snapshot_version = %s AND ingredient_matching_eligible = TRUE
            ORDER BY length(source_srno), source_srno
            """,
            (snapshot_version,),
        )
        recipe_rows = cursor.fetchall()

        cursor.execute(
            """
            SELECT source_srno, canonical_ingredient
            FROM snapshot_ingredient_line
            WHERE snapshot_version = %s
            ORDER BY length(source_srno), source_srno, line_no
            """,
            (snapshot_version,),
        )
        line_rows = cursor.fetchall()

    ingredients_by_srno: dict[str, list[str]] = {}
    seen_by_srno: dict[str, set[str]] = {}
    for row in line_rows:
        srno = row["source_srno"]
        canonical = str(row["canonical_ingredient"]).strip()
        if not canonical:
            continue
        key = normalize_for_cache(canonical)
        seen = seen_by_srno.setdefault(srno, set())
        if key not in seen:
            seen.add(key)
            ingredients_by_srno.setdefault(srno, []).append(canonical)

    eligible: list[_EligibleRecipe] = []
    for row in recipe_rows:
        srno = row["source_srno"]
        canonical_list = tuple(ingredients_by_srno.get(srno, ()))
        if not canonical_list:
            continue
        dish_name = (
            row["translated_recipe_name"].strip()
            or row["recipe_name"].strip()
            or f"Recipe {srno}"
        )
        cache_key = compute_role_cache_key(
            classifier_version, dish_name, canonical_list
        )
        eligible.append(
            _EligibleRecipe(
                source_srno=srno,
                dish_name=dish_name,
                canonical_ingredients=canonical_list,
                cache_key=cache_key,
            )
        )

    if not eligible:
        raise RoleClassificationError(
            f"snapshot '{snapshot_version}' has no eligible recipes to classify"
        )
    return eligible


def _already_classified_srnos(
    connection: psycopg.Connection,
    snapshot_version: str,
    eligible: Sequence[_EligibleRecipe],
) -> set[str]:
    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT source_srno, cache_key, COUNT(*) AS cnt
            FROM snapshot_ingredient_role
            WHERE snapshot_version = %s
            GROUP BY source_srno, cache_key
            """,
            (snapshot_version,),
        )
        stored = {
            row["source_srno"]: (row["cache_key"], int(row["cnt"]))
            for row in cursor.fetchall()
        }

    done: set[str] = set()
    for item in eligible:
        record = stored.get(item.source_srno)
        if record is not None and record == (
            item.cache_key,
            len(item.canonical_ingredients),
        ):
            done.add(item.source_srno)
    return done


def _lookup_cached_labels(
    connection: psycopg.Connection,
    snapshot_version: str,
    recipe: _EligibleRecipe,
) -> list[dict[str, Any]] | None:
    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT snapshot_version, source_srno
            FROM snapshot_ingredient_role
            WHERE cache_key = %s AND snapshot_version <> %s
            ORDER BY updated_at DESC
            LIMIT 1
            """,
            (recipe.cache_key, snapshot_version),
        )
        match = cursor.fetchone()
        if match is None:
            return None
        cursor.execute(
            """
            SELECT canonical_name, role, confidence, method, classifier_version,
                   review_status, source_run_id, reviewer, reason
            FROM snapshot_ingredient_role
            WHERE snapshot_version = %s AND source_srno = %s AND cache_key = %s
            """,
            (match["snapshot_version"], match["source_srno"], recipe.cache_key),
        )
        rows = cursor.fetchall()

    by_key = {normalize_for_cache(r["canonical_name"]): r for r in rows}
    expected_keys = [normalize_for_cache(c) for c in recipe.canonical_ingredients]
    if len(rows) != len(expected_keys) or any(k not in by_key for k in expected_keys):
        return None
    return [by_key[k] for k in expected_keys]


def dry_run_role_classification(
    database_url: str,
    request: ClassificationRunRequest,
) -> DryRunSummary:
    try:
        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            eligible = _load_eligible_recipes(
                connection, request.snapshot_version, request.classifier_version
            )
            done = _already_classified_srnos(
                connection, request.snapshot_version, eligible
            )
            cache_hits = 0
            provider_calls = 0
            for recipe in eligible:
                if recipe.source_srno in done:
                    continue
                if (
                    _lookup_cached_labels(
                        connection, request.snapshot_version, recipe
                    )
                    is not None
                ):
                    cache_hits += 1
                else:
                    provider_calls += 1
    except psycopg.Error as exc:
        raise SnapshotStorageError("unable to run classification dry-run") from exc

    return DryRunSummary(
        snapshot_version=request.snapshot_version,
        classifier_version=request.classifier_version,
        eligible_recipes=len(eligible),
        already_classified_recipes=len(done),
        cache_hit_recipes=cache_hits,
        expected_provider_calls=provider_calls,
    )


def run_role_classification(
    database_url: str,
    request: ClassificationRunRequest,
    classifier: RoleClassifierPort,
) -> ClassificationRunSummary:
    dry_run = dry_run_role_classification(database_url, request)
    run_id = f"role-run-{uuid.uuid4().hex[:12]}"
    now = datetime.now(UTC)
    provider_calls = 0
    cache_hits = 0
    outage_errors: list[str] = []

    try:
        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            eligible = _load_eligible_recipes(
                connection, request.snapshot_version, request.classifier_version
            )
            done = _already_classified_srnos(
                connection, request.snapshot_version, eligible
            )

            pending_recipes = [r for r in eligible if r.source_srno not in done]
            batch_size = max(1, request.batch_size)
            for start in range(0, len(pending_recipes), batch_size):
                batch = pending_recipes[start : start + batch_size]
                for recipe in batch:
                    cached = _lookup_cached_labels(
                        connection, request.snapshot_version, recipe
                    )
                    if cached is not None:
                        _persist_cached_recipe_labels(
                            connection,
                            snapshot_version=request.snapshot_version,
                            recipe=recipe,
                            run_id=run_id,
                            cached_rows=cached,
                        )
                        connection.commit()
                        cache_hits += 1
                        continue

                    recipe_input = ClassifierInput(
                        source_srno=recipe.source_srno,
                        dish_name=recipe.dish_name,
                        canonical_ingredients=recipe.canonical_ingredients,
                    )
                    try:
                        raw_output = classifier.classify_recipe(recipe_input)
                        provider_calls += 1
                        evaluation = evaluate_classifier_output(
                            recipe_input, raw_output
                        )
                        retries = 0
                        while (
                            not evaluation.structurally_valid
                            and retries < MAX_MALFORMED_RETRIES
                        ):
                            retries += 1
                            raw_output = classifier.classify_recipe(recipe_input)
                            provider_calls += 1
                            evaluation = evaluate_classifier_output(
                                recipe_input, raw_output
                            )
                    except ClassifierProviderError as exc:
                        outage_errors.append(str(exc))
                        break

                    _persist_evaluated_recipe_labels(
                        connection,
                        snapshot_version=request.snapshot_version,
                        classifier_version=request.classifier_version,
                        recipe=recipe,
                        run_id=run_id,
                        labels=evaluation.labels,
                    )
                    connection.commit()

                if outage_errors:
                    break

            summary = _summarize_and_write_report(
                connection,
                snapshot_version=request.snapshot_version,
                classifier_version=request.classifier_version,
                run_id=run_id,
                eligible=eligible,
                cache_hit_recipes=cache_hits,
                provider_calls=provider_calls,
                dry_run=dry_run,
                outage_errors=outage_errors,
                report_root=request.report_root,
                started_at=now,
            )
            connection.commit()
            return summary
    except psycopg.Error as exc:
        raise SnapshotStorageError("unable to execute role classification") from exc


def _persist_evaluated_recipe_labels(
    connection: psycopg.Connection,
    *,
    snapshot_version: str,
    classifier_version: str,
    recipe: _EligibleRecipe,
    run_id: str,
    labels: Sequence[EvaluatedIngredientLabel],
) -> None:
    now = datetime.now(UTC)
    with connection.cursor() as cursor:
        cursor.execute(
            """
            DELETE FROM snapshot_ingredient_role
            WHERE snapshot_version = %s AND source_srno = %s
            """,
            (snapshot_version, recipe.source_srno),
        )
        for label in labels:
            cursor.execute(
                """
                INSERT INTO snapshot_ingredient_role (
                    snapshot_version, source_srno, canonical_name, role,
                    confidence, method, classifier_version, review_status,
                    run_id, source_run_id, cache_key, reviewer, reason, updated_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NULL, %s, %s)
                """,
                (
                    snapshot_version,
                    recipe.source_srno,
                    label.canonical_name,
                    label.role.value if label.role is not None else None,
                    label.confidence,
                    ClassificationMethod.LLM.value,
                    classifier_version,
                    label.review_status.value,
                    run_id,
                    run_id,
                    recipe.cache_key,
                    label.reason,
                    now,
                ),
            )


def _persist_cached_recipe_labels(
    connection: psycopg.Connection,
    *,
    snapshot_version: str,
    recipe: _EligibleRecipe,
    run_id: str,
    cached_rows: Sequence[dict[str, Any]],
) -> None:
    now = datetime.now(UTC)
    with connection.cursor() as cursor:
        cursor.execute(
            """
            DELETE FROM snapshot_ingredient_role
            WHERE snapshot_version = %s AND source_srno = %s
            """,
            (snapshot_version, recipe.source_srno),
        )
        for target_name, row in zip(
            recipe.canonical_ingredients, cached_rows, strict=True
        ):
            cursor.execute(
                """
                INSERT INTO snapshot_ingredient_role (
                    snapshot_version, source_srno, canonical_name, role,
                    confidence, method, classifier_version, review_status,
                    run_id, source_run_id, cache_key, reviewer, reason, updated_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    snapshot_version,
                    recipe.source_srno,
                    target_name,
                    row["role"],
                    row["confidence"],
                    row["method"],
                    row["classifier_version"],
                    row["review_status"],
                    run_id,
                    row["source_run_id"],
                    recipe.cache_key,
                    row["reviewer"],
                    row["reason"],
                    now,
                ),
            )


def apply_role_review_decisions(
    database_url: str,
    *,
    snapshot_version: str,
    decisions: Sequence[ReviewDecision],
    report_root: Path,
) -> ClassificationRunSummary:
    if not decisions:
        raise RoleClassificationError("at least one review decision is required")

    run_id = f"role-review-{uuid.uuid4().hex[:12]}"
    now = datetime.now(UTC)
    try:
        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    SELECT classifier_version
                    FROM classification_run
                    WHERE snapshot_version = %s
                    ORDER BY updated_at DESC
                    LIMIT 1
                    """,
                    (snapshot_version,),
                )
                latest_run = cursor.fetchone()
                if latest_run is None:
                    raise RoleClassificationError(
                        f"no classification run exists for snapshot '{snapshot_version}'"
                    )
                classifier_version = str(latest_run["classifier_version"])

                for decision in decisions:
                    cursor.execute(
                        """
                        SELECT canonical_name, review_status
                        FROM snapshot_ingredient_role
                        WHERE snapshot_version = %s
                          AND source_srno = %s
                          AND lower(canonical_name) = lower(%s)
                        """,
                        (
                            snapshot_version,
                            decision.source_srno,
                            decision.canonical_name.strip(),
                        ),
                    )
                    existing = cursor.fetchone()
                    if existing is None or existing["review_status"] not in {
                        RoleReviewStatus.PENDING_REVIEW.value,
                        RoleReviewStatus.REJECTED.value,
                    }:
                        raise RoleClassificationError(
                            f"'{decision.canonical_name}' on recipe "
                            f"'{decision.source_srno}' is not a pending review item"
                        )

                    next_status = (
                        RoleReviewStatus.APPROVED
                        if decision.action is ReviewDecisionAction.APPROVE
                        else RoleReviewStatus.REJECTED
                    )
                    cursor.execute(
                        """
                        UPDATE snapshot_ingredient_role
                        SET role = %s,
                            confidence = NULL,
                            method = %s,
                            review_status = %s,
                            run_id = %s,
                            reviewer = %s,
                            reason = NULL,
                            updated_at = %s
                        WHERE snapshot_version = %s
                          AND source_srno = %s
                          AND canonical_name = %s
                        """,
                        (
                            decision.role.value,
                            ClassificationMethod.MANUAL_REVIEW.value,
                            next_status.value,
                            run_id,
                            decision.reviewer,
                            now,
                            snapshot_version,
                            decision.source_srno,
                            existing["canonical_name"],
                        ),
                    )

            eligible = _load_eligible_recipes(
                connection, snapshot_version, classifier_version
            )
            summary = _summarize_and_write_report(
                connection,
                snapshot_version=snapshot_version,
                classifier_version=classifier_version,
                run_id=run_id,
                eligible=eligible,
                cache_hit_recipes=0,
                provider_calls=0,
                dry_run=None,
                outage_errors=[],
                report_root=report_root,
                started_at=now,
            )
            connection.commit()
            return summary
    except psycopg.Error as exc:
        raise SnapshotStorageError("unable to apply role review decisions") from exc


def _summarize_and_write_report(
    connection: psycopg.Connection,
    *,
    snapshot_version: str,
    classifier_version: str,
    run_id: str,
    eligible: Sequence[_EligibleRecipe],
    cache_hit_recipes: int,
    provider_calls: int,
    dry_run: DryRunSummary | None,
    outage_errors: Sequence[str],
    report_root: Path,
    started_at: datetime,
) -> ClassificationRunSummary:
    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT source_srno, canonical_name, role, confidence, method,
                   classifier_version, review_status, run_id, source_run_id,
                   reviewer, reason
            FROM snapshot_ingredient_role
            WHERE snapshot_version = %s
            ORDER BY length(source_srno), source_srno, canonical_name
            """,
            (snapshot_version,),
        )
        all_rows = cursor.fetchall()

    dish_by_srno = {r.source_srno: r.dish_name for r in eligible}
    expected_count_by_srno = {
        r.source_srno: len(r.canonical_ingredients) for r in eligible
    }
    rows_by_srno: dict[str, list[dict[str, Any]]] = {}
    for row in all_rows:
        rows_by_srno.setdefault(row["source_srno"], []).append(row)

    completed_recipes = 0
    fully_approved_recipes = 0
    for recipe in eligible:
        r_rows = rows_by_srno.get(recipe.source_srno, [])
        if len(r_rows) == expected_count_by_srno[recipe.source_srno]:
            completed_recipes += 1
            if all(
                r["review_status"] == RoleReviewStatus.APPROVED.value
                and r["role"] is not None
                for r in r_rows
            ):
                fully_approved_recipes += 1

    incomplete_recipes = len(eligible) - completed_recipes
    approved_labels = sum(
        1
        for r in all_rows
        if r["review_status"] == RoleReviewStatus.APPROVED.value
    )
    pending_labels = sum(
        1
        for r in all_rows
        if r["review_status"] == RoleReviewStatus.PENDING_REVIEW.value
    )
    rejected_labels = sum(
        1
        for r in all_rows
        if r["review_status"] == RoleReviewStatus.REJECTED.value
    )

    review_queue = [
        {
            "source_srno": r["source_srno"],
            "dish_name": dish_by_srno.get(r["source_srno"], ""),
            "canonical_name": r["canonical_name"],
            "draft_role": r["role"],
            "confidence": r["confidence"],
            "review_status": r["review_status"],
            "reason": r["reason"],
            "run_id": r["run_id"],
        }
        for r in all_rows
        if r["review_status"] != RoleReviewStatus.APPROVED.value
    ]

    report_dir = report_root / snapshot_version
    report_dir.mkdir(parents=True, exist_ok=True)
    json_path = report_dir / "role-classification-report.json"
    md_path = report_dir / "role-classification-report.md"

    payload = {
        "run_id": run_id,
        "snapshot_version": snapshot_version,
        "classifier_version": classifier_version,
        "eligible_recipes": len(eligible),
        "completed_recipes": completed_recipes,
        "incomplete_recipes": incomplete_recipes,
        "fully_approved_recipes": fully_approved_recipes,
        "cache_hit_recipes": cache_hit_recipes,
        "provider_calls": provider_calls,
        "approved_label_count": approved_labels,
        "pending_label_count": pending_labels,
        "rejected_label_count": rejected_labels,
        "dry_run": dry_run.model_dump() if dry_run is not None else None,
        "outage_errors": list(outage_errors),
        "review_queue": review_queue,
    }
    tmp_json = json_path.with_suffix(".json.tmp")
    tmp_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    tmp_json.replace(json_path)

    md_lines = [
        f"# Ingredient Role Classification Report — {snapshot_version}",
        "",
        f"- **Run ID:** `{run_id}`",
        f"- **Classifier version:** `{classifier_version}`",
        f"- **Eligible recipes:** {len(eligible)}",
        f"- **Completed recipes:** {completed_recipes}",
        f"- **Incomplete recipes:** {incomplete_recipes}",
        f"- **Fully approved recipes:** {fully_approved_recipes}",
        f"- **Cache-hit recipes:** {cache_hit_recipes}",
        f"- **Provider calls:** {provider_calls}",
        f"- **Labels:** {approved_labels} approved, {pending_labels} pending review, {rejected_labels} rejected",
    ]
    if outage_errors:
        md_lines.extend(["", "## Interrupted Run Notes", *[f"- {e}" for e in outage_errors]])
    tmp_md = md_path.with_suffix(".md.tmp")
    tmp_md.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    tmp_md.replace(md_path)

    status = "partial" if incomplete_recipes > 0 else "completed"
    now = datetime.now(UTC)
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO classification_run (
                run_id, snapshot_version, classifier_version, status,
                eligible_recipes, completed_recipes, incomplete_recipes,
                cache_hit_recipes, provider_calls, report_path,
                created_at, updated_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                run_id,
                snapshot_version,
                classifier_version,
                status,
                len(eligible),
                completed_recipes,
                incomplete_recipes,
                cache_hit_recipes,
                provider_calls,
                str(json_path),
                started_at,
                now,
            ),
        )

    return ClassificationRunSummary(
        run_id=run_id,
        snapshot_version=snapshot_version,
        classifier_version=classifier_version,
        eligible_recipes=len(eligible),
        completed_recipes=completed_recipes,
        incomplete_recipes=incomplete_recipes,
        fully_approved_recipes=fully_approved_recipes,
        cache_hit_recipes=cache_hit_recipes,
        provider_calls=provider_calls,
        approved_label_count=approved_labels,
        pending_label_count=pending_labels,
        rejected_label_count=rejected_labels,
        report_path=str(json_path),
    )


def _saved_role_from_row(row: dict[str, Any]) -> SavedIngredientRole:
    return SavedIngredientRole(
        snapshot_version=row["snapshot_version"],
        source_srno=row["source_srno"],
        canonical_name=row["canonical_name"],
        role=IngredientRole(row["role"]) if row["role"] is not None else None,
        confidence=row["confidence"],
        method=ClassificationMethod(row["method"]),
        classifier_version=row["classifier_version"],
        review_status=RoleReviewStatus(row["review_status"]),
        run_id=row["run_id"],
        source_run_id=row["source_run_id"],
        cache_key=row["cache_key"],
        reviewer=row["reviewer"],
        updated_at=row["updated_at"],
    )


def load_recipe_roles(
    database_url: str,
    snapshot_version: str,
    source_srno: str,
) -> tuple[SavedIngredientRole, ...]:
    """Storage-only read path used by Feature 4/7/10 (`get_essential_optional`)."""
    try:
        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    SELECT snapshot_version, source_srno, canonical_name, role,
                           confidence, method, classifier_version, review_status,
                           run_id, source_run_id, cache_key, reviewer, updated_at
                    FROM snapshot_ingredient_role
                    WHERE snapshot_version = %s AND source_srno = %s
                    ORDER BY canonical_name
                    """,
                    (snapshot_version, source_srno),
                )
                rows = cursor.fetchall()
        return tuple(_saved_role_from_row(row) for row in rows)
    except psycopg.Error as exc:
        raise SnapshotStorageError("unable to read saved ingredient roles") from exc


def load_snapshot_roles_by_recipe(
    database_url: str,
    snapshot_version: str,
) -> dict[str, tuple[SavedIngredientRole, ...]]:
    """Batch storage-only read of saved roles across an active snapshot."""
    try:
        with psycopg.connect(database_url, connect_timeout=5) as connection:
            ensure_schema(connection)
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    SELECT snapshot_version, source_srno, canonical_name, role,
                           confidence, method, classifier_version, review_status,
                           run_id, source_run_id, cache_key, reviewer, updated_at
                    FROM snapshot_ingredient_role
                    WHERE snapshot_version = %s
                    ORDER BY length(source_srno), source_srno, canonical_name
                    """,
                    (snapshot_version,),
                )
                rows = cursor.fetchall()
    except psycopg.Error as exc:
        raise SnapshotStorageError("unable to read snapshot ingredient roles") from exc

    grouped: dict[str, list[SavedIngredientRole]] = {}
    for row in rows:
        grouped.setdefault(row["source_srno"], []).append(_saved_role_from_row(row))
    return {srno: tuple(items) for srno, items in grouped.items()}

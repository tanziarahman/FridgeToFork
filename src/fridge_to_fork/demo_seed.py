"""Local demo catalogue seeding and background status coordination."""

from __future__ import annotations

import csv
import json
import logging
import os
import tempfile
import threading
from pathlib import Path
from typing import Any, Mapping

import psycopg
from psycopg.rows import dict_row

from .app_schema import ensure_app_schema
from .ingredient_roles.classifier import FakeRoleClassifier
from .recipe_data.importer import BundlePaths, ImportRequest, stage_import
from .recipe_data.importer.inputs import NUTRIENTS_PER_100G_FIELDS
from .recipe_data.roles import ClassificationRunRequest, run_role_classification
from .recipe_data.schema import ensure_schema
from .recipe_data.snapshots.promotion import promote_snapshot

logger = logging.getLogger(__name__)

DEMO_SNAPSHOT_VERSION = "demo-indian-v1"
DEMO_CLASSIFIER_VERSION = "demo-fake-v1"


class DemoSeedError(RuntimeError):
    """The local demo catalogue could not be prepared."""


def _ensure_tables(database_url: str) -> None:
    try:
        with psycopg.connect(database_url, connect_timeout=5) as conn:
            ensure_schema(conn)
            ensure_app_schema(conn)
            conn.commit()
    except psycopg.Error as exc:
        raise DemoSeedError("Database is not ready for the demo catalogue.") from exc


def _snapshot_counts(
    database_url: str, snapshot_version: str
) -> tuple[int, int, int, int]:
    with psycopg.connect(database_url, connect_timeout=5) as conn:
        with conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                "SELECT COUNT(*) AS cnt FROM snapshot_recipe WHERE snapshot_version = %s",
                (snapshot_version,),
            )
            recipes = int(cursor.fetchone()["cnt"])
            cursor.execute(
                """
                SELECT COUNT(*) AS cnt
                FROM snapshot_recipe
                WHERE snapshot_version = %s
                  AND ingredient_matching_eligible = TRUE
                """,
                (snapshot_version,),
            )
            eligible = int(cursor.fetchone()["cnt"])
            cursor.execute(
                """
                SELECT COUNT(*) AS role_rows,
                       COUNT(DISTINCT source_srno) AS recipe_rows
                FROM snapshot_ingredient_role
                WHERE snapshot_version = %s
                  AND role IS NOT NULL
                """,
                (snapshot_version,),
            )
            row = cursor.fetchone()
    return (
        recipes,
        eligible,
        int(row["role_rows"]),
        int(row["recipe_rows"]),
    )


def catalogue_status(database_url: str) -> dict[str, Any]:
    """Return a cheap, read-only readiness view for the demo catalogue."""
    try:
        with psycopg.connect(database_url, connect_timeout=3) as conn:
            with conn.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    SELECT to_regclass('active_snapshot_pointer') AS pointer_table,
                           to_regclass('snapshot_ingredient_role') AS role_table
                    """
                )
                tables = cursor.fetchone()
                if tables is None or tables["pointer_table"] is None:
                    return {
                        "available": False,
                        "roles_ready": False,
                        "snapshot_version": None,
                        "recipe_count": 0,
                        "classified_recipes": 0,
                    }
                cursor.execute(
                    "SELECT snapshot_version FROM active_snapshot_pointer WHERE slot = 'active'"
                )
                active = cursor.fetchone()
                if active is None:
                    return {
                        "available": False,
                        "roles_ready": False,
                        "snapshot_version": None,
                        "recipe_count": 0,
                        "classified_recipes": 0,
                    }
                version = str(active["snapshot_version"])
                cursor.execute(
                    "SELECT COUNT(*) AS cnt FROM snapshot_recipe WHERE snapshot_version = %s",
                    (version,),
                )
                recipe_count = int(cursor.fetchone()["cnt"])
                classified = 0
                if tables["role_table"] is not None:
                    cursor.execute(
                        """
                        SELECT COUNT(DISTINCT source_srno) AS cnt
                        FROM snapshot_ingredient_role
                        WHERE snapshot_version = %s AND role IS NOT NULL
                        """,
                        (version,),
                    )
                    classified = int(cursor.fetchone()["cnt"])
    except psycopg.Error:
        return {
            "available": False,
            "roles_ready": False,
            "snapshot_version": None,
            "recipe_count": 0,
            "classified_recipes": 0,
        }
    return {
        "available": recipe_count > 0,
        "roles_ready": classified > 0,
        "snapshot_version": version,
        "recipe_count": recipe_count,
        "classified_recipes": classified,
    }


def _find_recipe_data(configured: Path | None) -> Path:
    candidates: list[Path] = []
    if configured is not None:
        candidates.append(configured)
    env_value = os.environ.get("RECIPE_DATA_DIR")
    if env_value:
        candidates.append(Path(env_value))
    candidates.extend(
        [
            Path.cwd() / "recipe-data",
            Path(__file__).resolve().parents[2] / "recipe-data",
        ]
    )
    for candidate in candidates:
        if (
            candidate / "IndianFoodDatasetCSV.csv"
        ).is_file() and (
            candidate / "recipe_project" / "recipes_with_nutrients.csv"
        ).is_file():
            return candidate
    raise DemoSeedError(
        "Recipe dataset was not found; mount or set RECIPE_DATA_DIR."
    )


def _read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or []), list(reader)


def _build_normalised_bundle(root: Path, work_dir: Path) -> BundlePaths:
    sub = root / "recipe_project"
    nutrient_rows = _read_csv(sub / "recipes_with_nutrients.csv")[1]
    derived = work_dir / "bundle"
    derived.mkdir(parents=True, exist_ok=True)

    calories_path = derived / "recipes_with_calories.csv"
    with calories_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["Srno", "RecipeName", "calories_per_serving"],
            lineterminator="\n",
        )
        writer.writeheader()
        for row in nutrient_rows:
            writer.writerow(
                {
                    "Srno": row.get("Srno", ""),
                    "RecipeName": row.get("RecipeName", ""),
                    "calories_per_serving": row.get("calories_per_serving", ""),
                }
            )

    _, ingredient_rows = _read_csv(sub / "ingredient_nutrients.csv")
    cache: dict[str, dict[str, Any]] = {}
    cache_keys = [
        "name",
        "matched",
        *NUTRIENTS_PER_100G_FIELDS,
        "score",
        "data_type",
        "query",
        "fdc_id",
    ]
    for row in ingredient_rows:
        name = row.get("name", "")
        if not name or name in cache:
            continue
        cache[name] = {key: row.get(key, "") for key in cache_keys}
    cache_path = derived / "kcal_cache.json"
    cache_path.write_text(json.dumps(cache), encoding="utf-8")

    return BundlePaths(
        source_recipes=root / "IndianFoodDatasetCSV.csv",
        recipes_with_nutrients=sub / "recipes_with_nutrients.csv",
        recipes_with_calories=calories_path,
        ingredient_grams=sub / "recipe_ingredients_grams.csv",
        ingredient_nutrients=sub / "ingredient_nutrients.csv",
        kcal_cache=cache_path,
    )


def _classify_snapshot(
    database_url: str, snapshot_version: str, report_root: Path
) -> None:
    request = ClassificationRunRequest(
        snapshot_version=snapshot_version,
        classifier_version=DEMO_CLASSIFIER_VERSION,
        report_root=report_root,
        batch_size=200,
    )
    run_role_classification(database_url, request, FakeRoleClassifier())


def ensure_demo_catalogue(
    database_url: str, *, recipe_data_dir: Path | None = None
) -> dict[str, Any]:
    """Stage, promote, and classify the local demo catalogue when needed."""
    _ensure_tables(database_url)
    with psycopg.connect(database_url, connect_timeout=5) as conn:
        with conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                "SELECT snapshot_version FROM active_snapshot_pointer WHERE slot = 'active'"
            )
            active = cursor.fetchone()
    if active is not None:
        version = str(active["snapshot_version"])
        recipe_count, eligible, role_rows, classified = _snapshot_counts(
            database_url, version
        )
        if role_rows > 0 and classified >= eligible:
            return {
                "snapshot_version": version,
                "recipe_count": recipe_count,
                "classified_recipes": classified,
                "seeded": False,
            }
        with tempfile.TemporaryDirectory(prefix="ftf-demo-reports-") as report_dir:
            _classify_snapshot(database_url, version, Path(report_dir))
        recipe_count, _eligible, _role_rows, classified = _snapshot_counts(
            database_url, version
        )
        return {
            "snapshot_version": version,
            "recipe_count": recipe_count,
            "classified_recipes": classified,
            "seeded": False,
        }

    root = _find_recipe_data(recipe_data_dir)
    with tempfile.TemporaryDirectory(prefix="ftf-demo-seed-") as temp_name:
        work_dir = Path(temp_name)
        bundle = _build_normalised_bundle(root, work_dir)
        request = ImportRequest(
            snapshot_version=DEMO_SNAPSHOT_VERSION,
            bundle=bundle,
            source_bundle_version="indian-food-dataset",
            transform_version="recipe-project",
            mapping_version="usda-cache-v1",
            report_root=work_dir / "reports",
        )
        result = stage_import(database_url, request)
        if result.status.value != "validated":
            error_codes = [
                finding.code
                for finding in result.report.findings
                if finding.severity.value == "error"
            ]
            raise DemoSeedError(
                "Recipe dataset validation failed: "
                + ", ".join(error_codes[:5] or ["unknown error"])
            )
        promote_snapshot(
            database_url, DEMO_SNAPSHOT_VERSION, approved_by="local-demo"
        )
        _classify_snapshot(database_url, DEMO_SNAPSHOT_VERSION, work_dir / "reports")
    recipe_count, _eligible, _role_rows, classified = _snapshot_counts(
        database_url, DEMO_SNAPSHOT_VERSION
    )
    return {
        "snapshot_version": DEMO_SNAPSHOT_VERSION,
        "recipe_count": recipe_count,
        "classified_recipes": classified,
        "seeded": True,
    }


class SeedCoordinator:
    """Runs demo seeding in a background thread and exposes its state."""

    def __init__(
        self, database_url: str, *, recipe_data_dir: Path | None = None
    ) -> None:
        self._database_url = database_url
        self._recipe_data_dir = recipe_data_dir
        self._lock = threading.Lock()
        self._started = False
        self._state: dict[str, Any] = {
            "state": "idle",
            "message": "Recipe catalogue has not been checked yet.",
        }

    def start(self) -> None:
        with self._lock:
            if self._started:
                return
            self._started = True
            self._state = {
                "state": "running",
                "message": "Preparing the recipe catalogue for first use.",
            }
        thread = threading.Thread(
            target=self._run, name="ftf-demo-seed", daemon=True
        )
        thread.start()

    def _run(self) -> None:
        try:
            outcome = ensure_demo_catalogue(
                self._database_url, recipe_data_dir=self._recipe_data_dir
            )
            with self._lock:
                self._state = {
                    "state": "ready",
                    "message": "Recipe catalogue ready.",
                    **outcome,
                }
        except Exception as exc:  # noqa: BLE001 - surfaced through status API
            logger.exception("Demo catalogue seeding failed")
            with self._lock:
                self._state = {
                    "state": "error",
                    "message": f"Recipe catalogue preparation failed: {exc}",
                }

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._state)

    def seed_now(self) -> dict[str, Any]:
        with self._lock:
            self._state = {
                "state": "running",
                "message": "Preparing the recipe catalogue.",
            }
        outcome = ensure_demo_catalogue(
            self._database_url, recipe_data_dir=self._recipe_data_dir
        )
        with self._lock:
            self._state = {
                "state": "ready",
                "message": "Recipe catalogue ready.",
                **outcome,
            }
        return dict(self._state)


def main() -> None:
    from .config import load_settings

    settings = load_settings()
    coordinator = SeedCoordinator(settings.database_url)
    result = coordinator.seed_now()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

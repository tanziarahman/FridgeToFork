"""Staging imports for the read-only recipe-data snapshot bundle."""

from __future__ import annotations

from dataclasses import replace

from .models import BundleExpectation, BundlePaths, ImportRequest, StageImportResult


def stage_import(database_url: str, request: ImportRequest) -> StageImportResult:
    """Validate a bundle, write durable reports, and stage or reject the run.

    Importing never changes the active snapshot pointer. Promotion is a separate
    explicit operation in :mod:`fridge_to_fork.recipe_data.snapshots`.
    """

    from ..quality.reporting import write_reports
    from ..snapshots.staging import persist_prepared_import
    from .validation import validate_import

    prepared = validate_import(request)
    manifest = write_reports(
        prepared.report, prepared.manifest, prepared.report_paths
    )
    prepared = replace(prepared, manifest=manifest)
    persist_prepared_import(database_url, prepared)
    return StageImportResult(
        status=prepared.status,
        report=prepared.report,
        report_paths=prepared.report_paths,
        manifest=manifest,
    )


__all__ = [
    "BundleExpectation",
    "BundlePaths",
    "ImportRequest",
    "StageImportResult",
    "stage_import",
]

"""Quality-report rendering and durable report output."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from ..importer.models import ImportManifest, QualityReport, ReportPaths


def _write_text_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(content, encoding="utf-8", newline="\n")
    temporary.replace(path)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _bullets(items: list[str]) -> list[str]:
    return [f"- {item}" for item in items] if items else ["- None."]


def render_markdown(report: QualityReport) -> str:
    summary = report.summary
    lines: list[str] = [
        f"# Recipe Data Quality Report: {report.snapshot_version}",
        "",
        f"- **Status:** `{report.status.value}`",
        f"- **Generated:** {report.generated_at.isoformat()}",
        f"- **Source bundle version:** `{report.source_bundle_version}`",
        f"- **Transform version:** `{report.transform_version}`",
        f"- **Mapping version:** `{report.mapping_version}`",
        "",
        "## Summary",
        "",
        f"- Source rows: {summary.source_rows}",
        f"- Accepted rows: {summary.accepted_rows}",
        f"- Rejected rows: {summary.rejected_rows}",
        "- Ingredient-matching eligible rows: "
        f"{summary.ingredient_matching_eligible_rows}",
        f"- Missing translation rows: {summary.missing_translation_rows}",
        f"- Duplicate title groups: {summary.duplicate_title_groups}",
        f"- Ingredient lines: {summary.ingredient_line_count}",
        f"- Nutrition export rows: {summary.nutrition_export_rows}",
        f"- Calorie export rows: {summary.calorie_export_rows}",
        f"- Nutrient mapping rows: {summary.nutrient_mapping_rows}",
        "",
        "## Findings",
        "",
    ]
    if report.findings:
        for finding in report.findings:
            lines.append(
                f"- **{finding.severity.value.upper()} `{finding.code}`** — "
                f"{finding.message}"
            )
            lines.extend(
                f"  - {example}" for example in finding.examples
            )
    else:
        lines.append("- No findings.")

    lines.extend(
        [
            "",
            "## Missing translated ingredients",
            "",
            "Recipes in this section are retained for visibility but excluded "
            "from ingredient matching until reviewed.",
            "",
            *_bullets(
                [
                    f"Srno {item.source_srno}: {item.recipe_name} "
                    f"(excluded from ingredient matching: "
                    f"{str(item.excluded_from_ingredient_matching).lower()})"
                    for item in report.missing_translation_recipes
                ]
            ),
            "",
            "## Duplicate recipe titles",
            "",
            *_bullets(
                [
                    f"{item.title}: {item.count} rows "
                    f"(Srno {', '.join(item.source_srnos)})"
                    for item in report.duplicate_titles
                ]
            ),
            "",
            "## Ingredient conversion and unit outliers",
            "",
            "Conversion statuses: "
            + (
                ", ".join(
                    f"`{status or 'blank'}`={count}"
                    for status, count in report.conversion_status_counts.items()
                )
                if report.conversion_status_counts
                else "none"
            ),
            "",
            *_bullets(
                [
                    f"Srno {item.source_srno}, line {item.line_no}: "
                    f"{item.raw_text!r} -> {item.grams} g — {item.reason}"
                    for item in report.unit_outliers
                ]
            ),
            "",
            "## Nutrition completeness",
            "",
        ]
    )
    nutrition = report.nutrition_completeness
    if nutrition is None:
        lines.append("- Nutrition summary unavailable because the input failed validation.")
    else:
        lines.extend(
            [
                f"- Recipes summarized: {nutrition.recipes}",
                f"- Calories complete/incomplete/missing flag: "
                f"{nutrition.calories_complete}/"
                f"{nutrition.calories_incomplete}/"
                f"{nutrition.calories_missing}",
                "- Missing calories per serving: "
                f"{nutrition.missing_calories_per_serving}",
                f"- Macro check ok/mismatch/blank: "
                f"{nutrition.macro_check_ok}/"
                f"{nutrition.macro_check_mismatch}/"
                f"{nutrition.macro_check_blank}",
                f"- Below 50 kcal/serving: {nutrition.very_low_calories}",
                f"- Above 1500 kcal/serving: {nutrition.very_high_calories}",
                "- Maximum calories per serving: "
                f"{nutrition.max_calories_per_serving}",
            ]
        )

    lines.extend(["", "## Ingredient mapping review", ""])
    mapping = report.mapping_review
    if mapping is None:
        lines.append("- Mapping review unavailable because the input failed validation.")
    else:
        lines.extend(
            [
                f"- Total mappings: {mapping.total_mappings}",
                f"- Approved: {mapping.approved}",
                f"- Pending review: {mapping.pending_review}",
                f"- Unmatched: {mapping.unmatched}",
                f"- Rules: {mapping.rules}",
                "",
                "### High-impact mapping items",
                "",
            ]
        )
        lines.extend(
            _bullets(
                [
                    f"{item.ingredient_name}: status `{item.review_status}`, "
                    f"affected recipes={item.affected_recipe_count}, "
                    f"total grams={item.total_grams}, "
                    f"FDC={item.fdc_id or 'none'}, "
                    f"matched={item.matched_description or 'none'}"
                    for item in mapping.high_impact
                ]
            )
        )
    lines.append("")
    return "\n".join(lines)


def write_reports(
    report: QualityReport,
    manifest: ImportManifest,
    report_paths: ReportPaths,
) -> ImportManifest:
    report_json = json.dumps(
        report.model_dump(mode="json"),
        indent=2,
        sort_keys=True,
        ensure_ascii=False,
    ) + "\n"
    report_markdown = render_markdown(report)
    _write_text_atomic(report_paths.json_report, report_json)
    _write_text_atomic(report_paths.markdown_report, report_markdown)
    output_hashes = {
        "quality_report_json": _sha256_bytes(report_json.encode("utf-8")),
        "quality_report_markdown": _sha256_bytes(report_markdown.encode("utf-8")),
    }
    updated_manifest = manifest.model_copy(update={"output_hashes": output_hashes})
    manifest_json = json.dumps(
        updated_manifest.model_dump(mode="json"),
        indent=2,
        sort_keys=True,
        ensure_ascii=False,
    ) + "\n"
    _write_text_atomic(report_paths.manifest, manifest_json)
    return updated_manifest

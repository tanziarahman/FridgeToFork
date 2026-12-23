"""Ingredient-line, unit-outlier, and nutrient-mapping validation."""

from __future__ import annotations

from collections import Counter

from .common import clean_text, optional_float, parse_int
from .inputs import NUTRIENTS_PER_100G_FIELDS, ParsedTable
from .models import (
    HighImpactMapping,
    IngredientLineRecord,
    MappingReview,
    QualityFinding,
    Severity,
    UnitOutlier,
)
from .records import NutrientMapping


def parse_gram_lines(
    table: ParsedTable,
    snapshot_version: str,
    findings: list[QualityFinding],
) -> list[IngredientLineRecord]:
    if not table.read_ok or not table.schema_valid:
        return []
    lines: list[IngredientLineRecord] = []
    for line_number, row in table.rows:
        raw_line_no = clean_text(row.get("line_no"))
        line_no = parse_int(raw_line_no)
        srno = clean_text(row.get("Srno"))
        if line_no is None:
            findings.append(
                QualityFinding(
                    code="malformed_row",
                    severity=Severity.ERROR,
                    message=(
                        f"ingredient_grams: line {line_number} has invalid "
                        f"line_no {raw_line_no!r}"
                    ),
                    examples=(
                        f"ingredient_grams line {line_number}: "
                        f"line_no={raw_line_no!r}",
                    ),
                )
            )
            continue
        lines.append(
            IngredientLineRecord(
                snapshot_version=snapshot_version,
                recipe_id=f"recipe-{srno}",
                source_srno=srno,
                line_no=line_no,
                raw_text=clean_text(row.get("raw")),
                ingredient_name=clean_text(row.get("name")),
                synonyms=clean_text(row.get("synonyms")),
                qty=optional_float(row.get("qty")),
                unit=clean_text(row.get("unit")),
                grams=optional_float(row.get("grams")),
                conversion_status=clean_text(row.get("status")),
            )
        )
    return lines


def parse_nutrient_mappings(table: ParsedTable) -> list[NutrientMapping]:
    if not table.read_ok or not table.schema_valid:
        return []
    mappings: list[NutrientMapping] = []
    for _, row in table.rows:
        name = clean_text(row.get("name"))
        matched = clean_text(row.get("matched"))
        fdc_id = clean_text(row.get("fdc_id"))
        data_type = clean_text(row.get("data_type"))
        query = clean_text(row.get("query"))
        if (
            (not matched and not fdc_id)
            or matched.casefold().startswith("error:")
        ):
            review_status = "unmatched"
        elif data_type.casefold() == "rule" or matched.casefold() == "no calories":
            review_status = "rule"
        else:
            review_status = "pending_review"
        mappings.append(
            NutrientMapping(
                name=name,
                matched_description=matched,
                fdc_id=fdc_id,
                data_type=data_type,
                match_score=optional_float(row.get("score")),
                query=query,
                total_grams=optional_float(row.get("total_g")),
                nutrients_per_100g={
                    field: optional_float(row.get(field))
                    for field in NUTRIENTS_PER_100G_FIELDS
                },
                review_status=review_status,
            )
        )
    return mappings


def build_mapping_review(
    mappings: list[NutrientMapping],
    ingredient_lines: list[IngredientLineRecord],
) -> MappingReview:
    affected_recipes: dict[str, set[str]] = {}
    affected_grams: dict[str, float] = {}
    for line in ingredient_lines:
        key = line.ingredient_name.casefold().strip()
        affected_recipes.setdefault(key, set()).add(line.source_srno)
        if line.grams is not None and line.grams > 0:
            affected_grams[key] = affected_grams.get(key, 0.0) + line.grams

    counts = Counter(mapping.review_status for mapping in mappings)
    high_impact: list[HighImpactMapping] = []
    for mapping in mappings:
        key = mapping.name.casefold().strip()
        recipe_count = len(affected_recipes.get(key, set()))
        if mapping.review_status == "approved" or recipe_count == 0:
            continue
        high_impact.append(
            HighImpactMapping(
                ingredient_name=mapping.name,
                review_status=mapping.review_status,
                matched_description=mapping.matched_description or None,
                fdc_id=mapping.fdc_id or None,
                data_type=mapping.data_type or None,
                match_score=mapping.match_score,
                affected_recipe_count=recipe_count,
                total_grams=affected_grams.get(key, 0.0),
            )
        )
    high_impact.sort(
        key=lambda item: (
            -item.affected_recipe_count,
            -item.total_grams,
            item.ingredient_name.casefold(),
        )
    )
    return MappingReview(
        total_mappings=len(mappings),
        approved=counts.get("approved", 0),
        pending_review=counts.get("pending_review", 0),
        unmatched=counts.get("unmatched", 0),
        rules=counts.get("rule", 0),
        high_impact=tuple(high_impact),
    )


def build_unit_outliers(
    ingredient_lines: list[IngredientLineRecord],
    findings: list[QualityFinding],
) -> tuple[UnitOutlier, ...]:
    outliers = tuple(
        UnitOutlier(
            source_srno=line.source_srno,
            line_no=line.line_no,
            ingredient_name=line.ingredient_name,
            raw_text=line.raw_text,
            grams=line.grams,
            reason=(
                "grams estimate exceeds 5000 g per ingredient line"
                if line.grams > 5000.0
                else "negative grams estimate"
            ),
        )
        for line in ingredient_lines
        if line.grams is not None and (line.grams > 5000.0 or line.grams < 0.0)
    )
    if outliers:
        findings.append(
            QualityFinding(
                code="unit_outlier",
                severity=Severity.WARNING,
                message=(
                    f"{len(outliers)} ingredient line(s) have implausible "
                    "gram estimates"
                ),
                examples=tuple(
                    f"Srno {item.source_srno} line {item.line_no}: "
                    f"{item.raw_text!r} -> {item.grams} g"
                    for item in outliers[:25]
                ),
            )
        )
    return outliers

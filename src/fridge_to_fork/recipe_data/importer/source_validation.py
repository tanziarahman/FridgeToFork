"""Source recipe-row validation and identity/title reporting."""

from __future__ import annotations

from .common import clean_text, parse_positive_servings
from .inputs import ParsedTable
from .models import (
    DuplicateTitle,
    ImportRequest,
    MissingTranslationRecipe,
    QualityFinding,
    RecipeRecord,
    Severity,
)


def parse_source_recipes(
    table: ParsedTable,
    request: ImportRequest,
    findings: list[QualityFinding],
) -> tuple[list[RecipeRecord], list[MissingTranslationRecipe], list[DuplicateTitle], int]:
    if not table.read_ok or not table.schema_valid:
        return [], [], [], table.total_rows

    recipes: list[RecipeRecord] = []
    seen_srnos: set[str] = set()
    rejected_rows = table.malformed_rows
    for line_number, row in table.rows:
        srno = clean_text(row.get("Srno"))
        row_has_error = False
        if not srno:
            findings.append(
                QualityFinding(
                    code="missing_srno",
                    severity=Severity.ERROR,
                    message=f"source line {line_number}: missing Srno",
                    examples=(f"line {line_number}",),
                )
            )
            row_has_error = True
        elif srno in seen_srnos:
            findings.append(
                QualityFinding(
                    code="duplicate_srno",
                    severity=Severity.ERROR,
                    message=f"source line {line_number}: duplicate Srno {srno!r}",
                    examples=(f"line {line_number}: Srno={srno}",),
                )
            )
            row_has_error = True
        else:
            seen_srnos.add(srno)

        raw_servings = clean_text(row.get("Servings"))
        servings = parse_positive_servings(raw_servings)
        if servings is None:
            findings.append(
                QualityFinding(
                    code="invalid_servings",
                    severity=Severity.ERROR,
                    message=(
                        f"source line {line_number}: Servings must be a positive "
                        f"integer, got {raw_servings!r}"
                    ),
                    examples=(f"line {line_number}: Servings={raw_servings!r}",),
                )
            )
            row_has_error = True

        if row_has_error or servings is None:
            rejected_rows += 1
            continue

        translated_ingredients = clean_text(row.get("TranslatedIngredients"))
        eligible = bool(translated_ingredients)
        translation_status = (
            "complete" if eligible else "missing_translated_ingredients"
        )

        for field in (
            "RecipeName",
            "TranslatedRecipeName",
            "Cuisine",
            "Course",
            "Diet",
            "Instructions",
            "TranslatedInstructions",
            "URL",
        ):
            if not clean_text(row.get(field)):
                findings.append(
                    QualityFinding(
                        code="missing_field",
                        severity=Severity.WARNING,
                        message=f"Srno {srno}: {field} is blank",
                        examples=(f"Srno {srno}: {field}",),
                    )
                )

        recipes.append(
            RecipeRecord(
                snapshot_version=request.snapshot_version,
                recipe_id=f"recipe-{srno}",
                source_srno=srno,
                recipe_name=clean_text(row.get("RecipeName")),
                translated_recipe_name=clean_text(row.get("TranslatedRecipeName")),
                ingredients_raw=clean_text(row.get("Ingredients")),
                translated_ingredients=translated_ingredients,
                prep_time_mins=clean_text(row.get("PrepTimeInMins")),
                cook_time_mins=clean_text(row.get("CookTimeInMins")),
                total_time_mins=clean_text(row.get("TotalTimeInMins")),
                servings=servings,
                cuisine=clean_text(row.get("Cuisine")),
                course=clean_text(row.get("Course")),
                diet=clean_text(row.get("Diet")),
                instructions=clean_text(row.get("Instructions")),
                translated_instructions=clean_text(row.get("TranslatedInstructions")),
                source_url=clean_text(row.get("URL")),
                translation_status=translation_status,
                ingredient_matching_eligible=eligible,
            )
        )

    missing_translations = tuple(
        MissingTranslationRecipe(
            source_srno=recipe.source_srno,
            recipe_name=recipe.translated_recipe_name or recipe.recipe_name,
            excluded_from_ingredient_matching=True,
        )
        for recipe in recipes
        if not recipe.ingredient_matching_eligible
    )
    if missing_translations:
        findings.append(
            QualityFinding(
                code="missing_translated_ingredients",
                severity=Severity.WARNING,
                message=(
                    f"{len(missing_translations)} recipe(s) are missing translated "
                    "ingredients; retained but excluded from ingredient matching"
                ),
                examples=tuple(
                    f"Srno {item.source_srno}: {item.recipe_name}"
                    for item in missing_translations[:25]
                ),
            )
        )

    title_groups: dict[str, list[str]] = {}
    for recipe in recipes:
        title = recipe.translated_recipe_name or recipe.recipe_name
        if title:
            title_groups.setdefault(title, []).append(recipe.source_srno)
    duplicate_titles = tuple(
        DuplicateTitle(
            title=title,
            count=len(srnos),
            source_srnos=tuple(srnos),
        )
        for title, srnos in title_groups.items()
        if len(srnos) > 1
    )
    if duplicate_titles:
        findings.append(
            QualityFinding(
                code="duplicate_recipe_titles",
                severity=Severity.WARNING,
                message=(
                    f"{len(duplicate_titles)} recipe title group(s) repeat; "
                    "recipes remain keyed by source Srno"
                ),
                examples=tuple(
                    f"{item.title}: {item.count} rows ({', '.join(item.source_srnos)})"
                    for item in duplicate_titles[:25]
                ),
            )
        )

    return recipes, list(missing_translations), list(duplicate_titles), rejected_rows

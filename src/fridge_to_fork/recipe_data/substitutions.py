"""Deterministic curated ingredient substitutions (Feature 7/8 boundary)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class SubstitutionSuggestion(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    ingredient: str
    substitute: str
    note: str


_CURATED_SUBSTITUTIONS: dict[str, tuple[tuple[str, str], ...]] = {
    "heavy cream": (
        ("coconut milk", "Use full-fat coconut milk 1:1 for curries and soups."),
        ("cashew cream", "Blend soaked cashews with water for rich body."),
    ),
    "cream": (
        ("evaporated milk", "Adds richness with lower fat."),
        ("plain yogurt", "Stir in off the heat to prevent curdling."),
    ),
    "paneer": (
        ("firm tofu", "Press well and pan-sear cubes before simmering."),
        ("halloumi", "Holds shape well; reduce added salt slightly."),
    ),
    "ghee": (
        ("unsalted butter", "Use 1:1 over medium heat."),
        ("neutral vegetable oil", "Suitable dairy-free cooking fat."),
    ),
    "butter": (
        ("ghee", "Higher smoke point with nutty aroma."),
        ("olive oil", "Use 3/4 the volume for savory sautéing."),
    ),
    "yogurt": (
        ("buttermilk", "Thin consistency; adjust liquid slightly."),
        ("coconut yogurt", "Dairy-free option for marinades and raita."),
    ),
    "curd": (
        ("plain Greek yogurt", "Loosen with a splash of water."),
    ),
    "lemon juice": (
        ("lime juice", "Use 1:1 for bright acidity."),
        ("amchur (dry mango powder)", "Use 1/2 tsp per tbsp lemon juice in dry dishes."),
    ),
    "tomato": (
        ("canned crushed tomatoes", "Use ~1/2 cup per medium fresh tomato."),
        ("tamarind pulp + sautéed onion", "Provides tang and base body."),
    ),
    "onion": (
        ("shallots", "Use equal weight; cooks slightly faster."),
        ("leek (white and light green parts)", "Mild savory allium base."),
    ),
    "garlic": (
        ("garlic powder", "Use 1/8 tsp per clove."),
        ("hing (asafoetida)", "A pinch tempered in hot oil adds savory depth."),
    ),
    "ginger": (
        ("ground ginger", "Use 1/4 tsp per 1 tbsp fresh grated ginger."),
    ),
    "rice": (
        ("quinoa", "Rinse well and simmer 15 minutes."),
        ("cauliflower rice", "Lighter low-carb base; sauté briefly."),
    ),
}


def suggest_ingredient_substitute(
    canonical_ingredient: str,
) -> tuple[SubstitutionSuggestion, ...]:
    key = " ".join(canonical_ingredient.strip().casefold().split())
    if not key:
        return ()
    entries = _CURATED_SUBSTITUTIONS.get(key, ())
    return tuple(
        SubstitutionSuggestion(ingredient=key, substitute=sub, note=note)
        for sub, note in entries
    )

"""Feature 4 adapter for the authoritative Feature 8 catalogue boundary."""

from typing import Protocol

from .contracts import CatalogResponse, IngredientCatalogQuery


class Feature8CatalogPort(Protocol):
    def query_ingredient_candidates(
        self, query: IngredientCatalogQuery
    ) -> CatalogResponse:
        """Resolve ingredients and return snapshot-bound catalogue candidates."""


class IngredientCatalog:
    def __init__(self, feature8_catalog: Feature8CatalogPort) -> None:
        self._feature8_catalog = feature8_catalog

    def search(self, query: IngredientCatalogQuery) -> CatalogResponse:
        """Forward a validated query without changing Feature 8's evidence."""
        return self._feature8_catalog.query_ingredient_candidates(query)

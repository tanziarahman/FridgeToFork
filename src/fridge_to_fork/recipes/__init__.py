"""Feature 7 recipe details boundary."""

from .service import (
    DetailStorageError,
    DetailUnavailableError,
    DetailValidationError,
    IngredientComparison,
    RecipeDetailService,
    RecipeDetailView,
    RecipeIngredientView,
    RelatedContent,
    RelatedLink,
    SelectionError,
    SelectionExpiredError,
    SelectionHandle,
    SelectionHandleService,
    SelectionNotFoundError,
    build_local_comparison,
    collect_related_content,
)

__all__ = [
    "DetailStorageError",
    "DetailUnavailableError",
    "DetailValidationError",
    "IngredientComparison",
    "RecipeDetailService",
    "RecipeDetailView",
    "RecipeIngredientView",
    "RelatedContent",
    "RelatedLink",
    "SelectionError",
    "SelectionExpiredError",
    "SelectionHandle",
    "SelectionHandleService",
    "SelectionNotFoundError",
    "build_local_comparison",
    "collect_related_content",
]

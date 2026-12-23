"""Feature 8 domain errors for durable recipe-data operations."""

from __future__ import annotations


class RecipeDataError(Exception):
    """Base error for recipe-data staging and snapshot operations."""


class SnapshotStorageError(RecipeDataError):
    """Raised when durable snapshot storage cannot complete an operation."""


class SnapshotPromotionError(RecipeDataError):
    """Raised when a snapshot is not eligible for explicit promotion."""

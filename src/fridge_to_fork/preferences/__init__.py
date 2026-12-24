"""Feature 3 preferences boundary."""

from .service import (
    PreferenceError,
    PreferenceField,
    PreferenceRevisionConflict,
    PreferenceService,
    PreferenceState,
    PreferenceStorageError,
    PreferenceUpdate,
    PreferenceValidationError,
    merge_preferences,
    validate_preference_update,
)

__all__ = [
    "PreferenceError",
    "PreferenceField",
    "PreferenceRevisionConflict",
    "PreferenceService",
    "PreferenceState",
    "PreferenceStorageError",
    "PreferenceUpdate",
    "PreferenceValidationError",
    "merge_preferences",
    "validate_preference_update",
]

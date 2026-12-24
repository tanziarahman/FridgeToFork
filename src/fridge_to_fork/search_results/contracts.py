"""Feature 6 result contracts and pure rendering/paging state."""

from __future__ import annotations

from enum import StrEnum
from typing import Any, Iterable

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..ingredient_search.contracts import (
    PreferenceEvidence,
    PreferenceValueStatus,
)
from ..recipe_data.nutrition import RecipeNutritionProfile
from ..search_start.contracts import SearchExecutionStatus, TerminalSearchStatus

INITIAL_RELIABLE_LIMIT = 3
INITIAL_OTHER_LIMIT = 3
PAGE_SIZE = 3


class ResultCursorError(RuntimeError):
    """Invalid, expired, repeated, or superseded continuation cursor."""


class ResultStorageError(RuntimeError):
    """Persistent result state failed safely."""


class CardSource(StrEnum):
    LOCAL = "local"
    WEB = "web"


class ResultSurfaceStatus(StrEnum):
    PENDING = "PENDING"
    RESULTS = "RESULTS"
    NO_MATCH = "NO_MATCH"
    PREFERENCE_NO_MATCH = "PREFERENCE_NO_MATCH"
    STALE = "STALE"
    UNAVAILABLE = "UNAVAILABLE"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    WEB_FALLBACK_UNAVAILABLE = "WEB_FALLBACK_UNAVAILABLE"
    WEB_PROVIDER_FAILURE = "WEB_PROVIDER_FAILURE"
    WEB_INVALID_EXTRACTION = "WEB_INVALID_EXTRACTION"
    WEB_FAILURE = "WEB_FAILURE"


class CaloriesDisplay(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    status: PreferenceValueStatus
    value: float | None = None
    label: str


def calories_display(nutrition: RecipeNutritionProfile | None) -> CaloriesDisplay:
    if nutrition is None or nutrition.calories.value is None:
        return CaloriesDisplay(
            status=PreferenceValueStatus.UNAVAILABLE,
            value=None,
            label="Calories unavailable",
        )
    cal = nutrition.calories
    if cal.status is PreferenceValueStatus.ESTIMATED:
        return CaloriesDisplay(
            status=PreferenceValueStatus.ESTIMATED,
            value=cal.value,
            label=f"~{cal.value:g} kcal (estimated)",
        )
    if cal.status is PreferenceValueStatus.KNOWN:
        return CaloriesDisplay(
            status=PreferenceValueStatus.KNOWN,
            value=cal.value,
            label=f"{cal.value:g} kcal",
        )
    return CaloriesDisplay(
        status=PreferenceValueStatus.UNAVAILABLE,
        value=None,
        label="Calories unavailable",
    )


class ResultCard(BaseModel):
    """Source-clear result card; every field is supplied upstream."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    candidate_id: str
    source: CardSource
    source_tag: str
    display_group: str = Field(pattern="^(RELIABLE|OTHER_POSSIBILITIES)$")
    rank: int = Field(ge=1)
    title: str
    cooking_time_mins: int | None = None
    calories: CaloriesDisplay
    match_status: str = "UNKNOWN"
    ingredient_summary: str = "Ingredient match unavailable"
    preference_evidence: tuple[PreferenceEvidence, ...] = ()
    snapshot_version: str | None = None
    source_url: str | None = None
    web_cache_key: str | None = None
    web_transient_ref: str | None = None
    unverified: bool = False

    @field_validator("candidate_id", "title")
    @classmethod
    def require_non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("candidate identity and title are required")
        return value.strip()

    @model_validator(mode="after")
    def validate_source_attribution(self) -> "ResultCard":
        if self.source is CardSource.WEB:
            if self.source_tag != "From the web":
                raise ValueError("web cards require the From the web tag")
            if not self.source_url or not self.source_url.startswith("https://"):
                raise ValueError("web cards require a validated https source URL")
            if not (self.web_cache_key or self.web_transient_ref):
                raise ValueError("web cards require a permitted/transient reference")
        else:
            if self.source_tag != "Local":
                raise ValueError("local cards require the Local tag")
        return self


class ResultStatusView(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    status: ResultSurfaceStatus
    terminal_status: TerminalSearchStatus | None = None
    action: str | None = None
    message: str = ""
    pending_operation_ref: str | None = None
    relaxation_proposal_id: str | None = None
    query_id: str | None = None
    conversation_id: str
    generation: int = 0
    preference_revision: int = 0


class ResultPageView(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    status: ResultStatusView
    query_id: str | None = None
    local_cards: tuple[ResultCard, ...] = ()
    web_cards: tuple[ResultCard, ...] = ()
    other_cards: tuple[ResultCard, ...] = ()
    continuation_cursor: str | None = None
    visible_reliable_count: int = 0
    visible_other_count: int = 0
    total_reliable_count: int = 0
    total_other_count: int = 0

    @property
    def visible_cards(self) -> tuple[ResultCard, ...]:
        return self.local_cards + self.web_cards + self.other_cards


class ResultStreamState(BaseModel):
    """Pure paging state; never re-ranks or recalculates candidate facts."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    query_id: str
    generation: int
    reliable: tuple[ResultCard, ...]
    other: tuple[ResultCard, ...]
    visible_reliable: int
    visible_other: int
    consumed_cursors: tuple[str, ...] = ()

    @classmethod
    def build(
        cls,
        query_id: str,
        generation: int,
        reliable_cards: Iterable[ResultCard],
        other_cards: Iterable[ResultCard],
        *,
        initial_reliable_limit: int = INITIAL_RELIABLE_LIMIT,
        initial_other_limit: int = INITIAL_OTHER_LIMIT,
    ) -> "ResultStreamState":
        reliable = _dedupe_and_sort(reliable_cards)
        seen = {card.candidate_id for card in reliable}
        other = tuple(
            card for card in _dedupe_and_sort(other_cards)
            if card.candidate_id not in seen
        )
        return cls(
            query_id=query_id,
            generation=generation,
            reliable=reliable,
            other=other,
            visible_reliable=min(max(0, initial_reliable_limit), len(reliable)),
            visible_other=min(max(0, initial_other_limit), len(other)),
        )

    def continuation_cursor(self) -> str | None:
        if (
            self.visible_reliable >= len(self.reliable)
            and self.visible_other >= len(self.other)
        ):
            return None
        return (
            f"v1:{self.query_id}:{self.generation}:"
            f"{self.visible_reliable}:{self.visible_other}"
        )

    def initial_slices(self) -> tuple[tuple[ResultCard, ...], tuple[ResultCard, ...]]:
        return (
            self.reliable[: self.visible_reliable],
            self.other[: self.visible_other],
        )

    def next_page(
        self, cursor: str, *, active_generation: int | None = None
    ) -> tuple["ResultStreamState", tuple[ResultCard, ...], tuple[ResultCard, ...]]:
        error = ResultCursorError
        if active_generation is not None and active_generation != self.generation:
            raise error("Results are stale; rerun the search.")
        token = (cursor or "").strip()
        if token in self.consumed_cursors:
            raise error("Continuation cursor was already used.")
        parts = token.split(":")
        if len(parts) != 5 or parts[0] != "v1":
            raise error("Continuation cursor is invalid.")
        if parts[1] != self.query_id:
            raise error("Continuation cursor belongs to another search.")
        try:
            token_gen = int(parts[2])
            token_r = int(parts[3])
            token_o = int(parts[4])
        except ValueError as exc:
            raise error("Continuation cursor is invalid.") from exc
        if token_gen != self.generation:
            raise error("Continuation cursor is stale.")
        if token_r != self.visible_reliable or token_o != self.visible_other:
            raise error("Continuation cursor does not match current results.")
        if token_r < 0 or token_o < 0:
            raise error("Continuation cursor is invalid.")

        new_r = min(len(self.reliable), token_r + PAGE_SIZE)
        remaining = PAGE_SIZE - (new_r - token_r)
        new_o = min(
            len(self.other),
            token_o + (remaining if new_r >= len(self.reliable) else 0),
        )
        if new_r == token_r and new_o == token_o:
            raise error("No additional results are available.")
        updated = self.model_copy(
            update={
                "visible_reliable": new_r,
                "visible_other": new_o,
                "consumed_cursors": (*self.consumed_cursors, token),
            }
        )
        appended = self.reliable[token_r:new_r] + self.other[token_o:new_o]
        return updated, appended, updated.other[token_o:new_o]

    def current_view(
        self,
        *,
        status: ResultStatusView,
        continuation_cursor: str | None,
    ) -> ResultPageView:
        reliable = self.reliable[: self.visible_reliable]
        other = self.other[: self.visible_other]
        local = tuple(card for card in reliable if card.source is CardSource.LOCAL)
        web = tuple(card for card in reliable if card.source is CardSource.WEB)
        return ResultPageView(
            status=status,
            query_id=self.query_id,
            local_cards=local,
            web_cards=web,
            other_cards=other,
            continuation_cursor=continuation_cursor,
            visible_reliable_count=len(reliable),
            visible_other_count=len(other),
            total_reliable_count=len(self.reliable),
            total_other_count=len(self.other),
        )

    def append_view(
        self,
        *,
        status: ResultStatusView,
        appended: tuple[ResultCard, ...],
        new_other: tuple[ResultCard, ...],
        continuation_cursor: str | None,
    ) -> ResultPageView:
        """View containing only newly appended page items (for UI append)."""
        local = tuple(card for card in appended if card.source is CardSource.LOCAL)
        web = tuple(card for card in appended if card.source is CardSource.WEB)
        return ResultPageView(
            status=status,
            query_id=self.query_id,
            local_cards=local,
            web_cards=web,
            other_cards=new_other,
            continuation_cursor=continuation_cursor,
            visible_reliable_count=self.visible_reliable,
            visible_other_count=self.visible_other,
            total_reliable_count=len(self.reliable),
            total_other_count=len(self.other),
        )


def _dedupe_and_sort(cards: Iterable[ResultCard]) -> tuple[ResultCard, ...]:
    seen: set[str] = set()
    ordered = sorted(cards, key=lambda card: (card.rank, card.candidate_id))
    result: list[ResultCard] = []
    # Also drop malformed cards that could not have been constructed via ResultCard.
    for card in ordered:
        if not isinstance(card, ResultCard):
            continue
        if card.candidate_id in seen:
            continue
        seen.add(card.candidate_id)
        result.append(card)
    return tuple(result)


def safe_validate_card(payload: dict[str, Any]) -> ResultCard | None:
    try:
        return ResultCard.model_validate(payload)
    except Exception:
        return None


def is_pending_result(status: ResultSurfaceStatus) -> bool:
    return status is ResultSurfaceStatus.PENDING


__all__ = [
    "CaloriesDisplay",
    "CardSource",
    "INITIAL_OTHER_LIMIT",
    "INITIAL_RELIABLE_LIMIT",
    "PAGE_SIZE",
    "ResultCard",
    "ResultCursorError",
    "ResultPageView",
    "ResultStatusView",
    "ResultStorageError",
    "ResultStreamState",
    "ResultSurfaceStatus",
    "calories_display",
    "is_pending_result",
    "safe_validate_card",
]

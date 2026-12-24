"""Feature 6 result list assembly, source grouping, and durable see-more paging."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import psycopg
from psycopg.rows import dict_row

from ..app_schema import ensure_app_schema
from ..ingredient_search.matching import CandidateDisplayGroup
from ..ingredient_search.contracts import PreferenceValueStatus
from ..recipe_data.dish_search import DishSearchStatus
from ..recipe_data.web_recipes import ValidatedWebRecipe
from ..search_start.contracts import (
    SearchExecutionResult,
    SearchExecutionStatus,
    TerminalSearchStatus,
)
from .contracts import (
    CaloriesDisplay,
    CardSource,
    INITIAL_OTHER_LIMIT,
    INITIAL_RELIABLE_LIMIT,
    ResultCard,
    ResultCursorError,
    ResultPageView,
    ResultStatusView,
    ResultStreamState,
    ResultStorageError,
    ResultSurfaceStatus,
    calories_display,
)


class ResultNotFoundError(ResultStorageError):
    """Unknown or foreign result query."""


class ResultsService:
    def __init__(self, database_url: str, *, clock=None) -> None:
        self._database_url = database_url
        self._clock = clock or (lambda: datetime.now(UTC))

    def build_cards(
        self, result: SearchExecutionResult
    ) -> tuple[tuple[ResultCard, ...], tuple[ResultCard, ...]]:
        reliable: list[ResultCard] = []
        other: list[ResultCard] = []

        if result.ingredient_outcome is not None:
            for ranked in result.ingredient_outcome.candidates:
                candidate = ranked.candidate
                card = ResultCard(
                    candidate_id=(
                        f"local:{candidate.snapshot_version}:{candidate.source_srno}"
                    ),
                    source=CardSource.LOCAL,
                    source_tag="Local",
                    display_group=(
                        "RELIABLE"
                        if ranked.display_group is CandidateDisplayGroup.RELIABLE
                        else "OTHER_POSSIBILITIES"
                    ),
                    rank=ranked.rank,
                    title=candidate.recipe_name,
                    cooking_time_mins=None,
                    calories=calories_display(None),
                    match_status=ranked.match_status.value,
                    ingredient_summary=self._ingredient_summary(ranked),
                    preference_evidence=candidate.preference_evidence,
                    snapshot_version=candidate.snapshot_version,
                )
                (reliable if ranked.display_group is CandidateDisplayGroup.RELIABLE else other).append(card)

        if result.dish_response is not None and result.dish_response.status in {
            DishSearchStatus.SUCCESS,
            DishSearchStatus.PREFERENCE_NO_MATCH,
        }:
            base_rank = len(reliable) + 1
            for index, dish in enumerate(result.dish_response.candidates, start=1):
                url = dish.source_url if dish.source_url.startswith("https://") else None
                reliable.append(
                    ResultCard(
                        candidate_id=f"local:{dish.snapshot_version}:{dish.source_srno}",
                        source=CardSource.LOCAL,
                        source_tag="Local",
                        display_group="RELIABLE",
                        rank=index,
                        title=dish.recipe_name,
                        cooking_time_mins=dish.total_time_mins,
                        calories=calories_display(dish.nutrition),
                        match_status=f"{dish.match_tier.value}_MATCH",
                        ingredient_summary="Ingredient match details in recipe view",
                        preference_evidence=dish.preference_evidence,
                        snapshot_version=dish.snapshot_version,
                        source_url=url,
                    )
                )
            offset = len(result.dish_response.candidates)
            for index, dish in enumerate(result.dish_response.near_misses, start=1):
                url = dish.source_url if dish.source_url.startswith("https://") else None
                other.append(
                    ResultCard(
                        candidate_id=f"local:{dish.snapshot_version}:{dish.source_srno}",
                        source=CardSource.LOCAL,
                        source_tag="Local",
                        display_group="OTHER_POSSIBILITIES",
                        rank=1000 + index,
                        title=dish.recipe_name,
                        cooking_time_mins=dish.total_time_mins,
                        calories=calories_display(dish.nutrition),
                        match_status=f"{dish.match_tier.value}_NEAR_MISS",
                        ingredient_summary="Near-miss dish name match",
                        preference_evidence=dish.preference_evidence,
                        snapshot_version=dish.snapshot_version,
                        source_url=url,
                    )
                )

        web_offset = len(reliable)
        for index, web in enumerate(result.web_candidates, start=1):
            recipe: ValidatedWebRecipe = web.recipe
            if not recipe.source_url.startswith("https://"):
                continue
            ref = web.cache_key or web.transient_ref
            if not ref:
                continue
            card = ResultCard(
                candidate_id=f"web:{ref}",
                source=CardSource.WEB,
                source_tag="From the web",
                display_group=(
                    "OTHER_POSSIBILITIES" if web.unverified else "RELIABLE"
                ),
                rank=(
                    2000 + index if web.unverified else web_offset + index
                ),
                title=recipe.title,
                cooking_time_mins=recipe.cook_time_mins,
                calories=calories_display(recipe.nutrition),
                match_status=(
                    "UNVERIFIED_WEB" if web.unverified else "VALIDATED_WEB"
                ),
                ingredient_summary=(
                    web.preference_failure_reason
                    or "Web recipe validated; ingredient comparison in recipe view"
                ),
                preference_evidence=(),
                snapshot_version=result.snapshot_version,
                source_url=recipe.source_url,
                web_cache_key=web.cache_key,
                web_transient_ref=web.transient_ref,
                unverified=web.unverified,
            )
            (other if web.unverified else reliable).append(card)

        def sort_cards(cards: list[ResultCard]) -> tuple[ResultCard, ...]:
            return tuple(sorted(cards, key=lambda card: (card.rank, card.candidate_id)))

        return sort_cards(reliable), sort_cards(other)

    @staticmethod
    def _ingredient_summary(ranked) -> str:
        matched = len(ranked.matched_user_ingredients)
        missing = len(ranked.missing_essential_ingredients)
        if missing:
            return f"You have {matched}; missing {missing} essential"
        if matched:
            return f"All {matched} matched ingredients available"
        return "Ingredient match uncertain"

    def status_view(self, result: SearchExecutionResult) -> ResultStatusView:
        if result.status is SearchExecutionStatus.IN_PROGRESS:
            return ResultStatusView(
                status=ResultSurfaceStatus.PENDING,
                terminal_status=None,
                action=result.action,
                message="Search is still in progress.",
                pending_operation_ref=result.query_id,
                conversation_id=result.conversation_id,
                generation=result.generation,
                preference_revision=result.preference_revision,
            )
        terminal = result.terminal_status
        message = result.error_message or ""
        if result.status is SearchExecutionStatus.FAILED:
            return ResultStatusView(
                status=ResultSurfaceStatus.UNAVAILABLE,
                terminal_status=terminal,
                action=result.action,
                message=message or "Recipe search is temporarily unavailable.",
                conversation_id=result.conversation_id,
                generation=result.generation,
                preference_revision=result.preference_revision,
                query_id=result.query_id,
            )
        if terminal is TerminalSearchStatus.SUCCESS:
            status = ResultSurfaceStatus.RESULTS
            message = message or "Validated candidates from the catalogue."
        elif terminal is TerminalSearchStatus.PREFERENCE_NO_MATCH:
            status = ResultSurfaceStatus.PREFERENCE_NO_MATCH
            message = message or "No local recipe meets the current strict filters."
        elif terminal is TerminalSearchStatus.STALE:
            status = ResultSurfaceStatus.STALE
            message = message or "Catalogue changed; refresh and try again."
        elif terminal is TerminalSearchStatus.VALIDATION_ERROR:
            status = ResultSurfaceStatus.VALIDATION_ERROR
            message = message or "Please correct the search input."
        elif terminal is TerminalSearchStatus.UNAVAILABLE:
            status = ResultSurfaceStatus.UNAVAILABLE
            message = message or "Recipe search is temporarily unavailable."
        elif terminal is TerminalSearchStatus.WEB_PROVIDER_FAILURE:
            status = ResultSurfaceStatus.WEB_PROVIDER_FAILURE
            message = message or "Web recipe provider failed."
        elif terminal is TerminalSearchStatus.WEB_INVALID_EXTRACTION:
            status = ResultSurfaceStatus.WEB_INVALID_EXTRACTION
            message = message or "Web results could not be validated."
        elif terminal is TerminalSearchStatus.WEB_FALLBACK_UNAVAILABLE:
            status = ResultSurfaceStatus.WEB_FALLBACK_UNAVAILABLE
            message = message or "No local match and web fallback is unavailable."
        else:
            status = ResultSurfaceStatus.NO_MATCH
            message = message or "No recipes matched."
        return ResultStatusView(
            status=status,
            terminal_status=terminal,
            action=result.action,
            message=message,
            relaxation_proposal_id=result.relaxation_proposal_id,
            query_id=result.query_id,
            conversation_id=result.conversation_id,
            generation=result.generation,
            preference_revision=result.preference_revision,
        )

    def open(self, account_id: str, query_id: str) -> ResultPageView:
        result = self._load_result(account_id, query_id)
        status = self.status_view(result)
        reliable_cards, other_cards = self.build_cards(result)
        state = ResultStreamState.build(
            query_id,
            result.generation,
            reliable_cards,
            other_cards,
            initial_reliable_limit=INITIAL_RELIABLE_LIMIT,
            initial_other_limit=INITIAL_OTHER_LIMIT,
        )
        now = self._clock()
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor(row_factory=dict_row) as cursor:
                    cursor.execute(
                        """
                        INSERT INTO app_result_session (
                            query_id, account_id, conversation_id, generation,
                            visible_reliable, visible_other, consumed_cursors,
                            updated_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, '[]'::jsonb, %s)
                        ON CONFLICT (query_id) DO NOTHING
                        """,
                        (
                            query_id,
                            account_id,
                            result.conversation_id,
                            result.generation,
                            state.visible_reliable,
                            state.visible_other,
                            now,
                        ),
                    )
                    cursor.execute(
                        """
                        SELECT visible_reliable, visible_other, consumed_cursors
                        FROM app_result_session
                        WHERE query_id = %s AND account_id = %s
                        """,
                        (query_id, account_id),
                    )
                    session = cursor.fetchone()
                conn.commit()
        except psycopg.Error as exc:
            raise ResultStorageError("Unable to open result list.") from exc
        if session is None:
            raise ResultNotFoundError("Search result not found.")
        persisted = state.model_copy(
            update={
                "visible_reliable": min(
                    len(state.reliable), int(session["visible_reliable"])
                ),
                "visible_other": min(len(state.other), int(session["visible_other"])),
                "consumed_cursors": tuple(session["consumed_cursors"] or []),
            }
        )
        return persisted.current_view(
            status=status,
            continuation_cursor=persisted.continuation_cursor(),
        )

    def next_page(
        self, account_id: str, query_id: str, cursor: str
    ) -> ResultPageView:
        result = self._load_result(account_id, query_id)
        status = self.status_view(result)
        reliable_cards, other_cards = self.build_cards(result)
        base_state = ResultStreamState.build(
            query_id, result.generation, reliable_cards, other_cards
        )
        now = self._clock()
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor(row_factory=dict_row) as db_cursor:
                    db_cursor.execute(
                        """
                        SELECT active_generation FROM app_conversation
                        WHERE conversation_id = %s AND account_id = %s
                          AND deleted_at IS NULL
                        """,
                        (result.conversation_id, account_id),
                    )
                    conv = db_cursor.fetchone()
                    if conv is None:
                        raise ResultNotFoundError("Search result not found.")
                    active_generation = int(conv["active_generation"])
                    db_cursor.execute(
                        """
                        SELECT visible_reliable, visible_other, consumed_cursors
                        FROM app_result_session
                        WHERE query_id = %s AND account_id = %s
                        FOR UPDATE
                        """,
                        (query_id, account_id),
                    )
                    session = db_cursor.fetchone()
                    if session is None:
                        raise ResultNotFoundError("Search result not found.")
                    current = base_state.model_copy(
                        update={
                            "visible_reliable": min(
                                len(base_state.reliable),
                                int(session["visible_reliable"]),
                            ),
                            "visible_other": min(
                                len(base_state.other),
                                int(session["visible_other"]),
                            ),
                            "consumed_cursors": tuple(
                                session["consumed_cursors"] or []
                            ),
                        }
                    )
                    updated, appended, new_other = current.next_page(
                        cursor,
                        active_generation=active_generation,
                    )
                    db_cursor.execute(
                        """
                        UPDATE app_result_session
                        SET visible_reliable = %s, visible_other = %s,
                            consumed_cursors = %s::jsonb, updated_at = %s
                        WHERE query_id = %s AND account_id = %s
                        """,
                        (
                            updated.visible_reliable,
                            updated.visible_other,
                            json.dumps(list(updated.consumed_cursors)),
                            now,
                            query_id,
                            account_id,
                        ),
                    )
                conn.commit()
        except (ResultCursorError, ResultNotFoundError):
            raise
        except psycopg.Error as exc:
            raise ResultStorageError("Unable to load more results.") from exc
        return updated.append_view(
            status=status,
            appended=appended,
            new_other=new_other,
            continuation_cursor=updated.continuation_cursor(),
        )

    def _load_result(
        self, account_id: str, query_id: str
    ) -> SearchExecutionResult:
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor(row_factory=dict_row) as cursor:
                    cursor.execute(
                        """
                        SELECT payload FROM app_search_result_state
                        WHERE query_id = %s AND account_id = %s
                        """,
                        (query_id, account_id),
                    )
                    row = cursor.fetchone()
        except psycopg.Error as exc:
            raise ResultStorageError("Unable to load search results.") from exc
        if row is None:
            raise ResultNotFoundError("Search result not found.")
        return SearchExecutionResult.model_validate(row["payload"])


__all__ = ["ResultNotFoundError", "ResultsService"]

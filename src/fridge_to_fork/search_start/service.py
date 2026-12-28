"""Feature 1/2/3/4/5 search-start orchestration over the Feature 8 boundary."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any, Callable, Protocol, Sequence

import psycopg
from psycopg.rows import dict_row

from ..app_schema import ensure_app_schema
from ..conversations.service import (
    ConversationNotFoundError,
    ConversationService,
    ConversationValidationError,
)
from ..ingredient_search.catalog import Feature8CatalogPort
from ..ingredient_search.contracts import (
    CatalogReason,
    CatalogResponse,
    CatalogStatus,
    DietPreference,
    IngredientCatalogQuery,
)
from ..ingredient_search.outcomes import (
    IngredientSearchAction,
    resolve_ingredient_search,
)
from ..preferences.service import (
    PreferenceField,
    PreferenceRevisionConflict,
    PreferenceService,
    PreferenceState,
    PreferenceUpdate,
    merge_preferences,
)
from ..recipe_data.dish_search import (
    DishSearchStatus,
    LocalDishSearchResponse,
    search_local_dishes,
)
from ..recipe_data.ingredient_catalog import (
    CuisineOptionsResponse,
    SnapshotIngredientCatalogProvider,
    list_eligible_cuisines,
)
from ..recipe_data.nutrition import evaluate_preference_eligibility
from ..recipe_data.errors import RecipeDataError
from ..recipe_data.web_recipes import (
    RawWebRecipeCandidate,
    TransientWebRecipeStore,
    WebRecipeDisposition,
    process_and_store_web_candidate,
)
from .contracts import (
    CuisineSelectionResult,
    CuisineValidationStatus,
    IngredientSearchStartRequest,
    PreferenceView,
    RecipeNameSearchStartRequest,
    RelaxationConfirmation,
    RelaxationOption,
    RelaxationOptionKind,
    RelaxationProposal,
    SearchDispatchError,
    SearchExecutionResult,
    SearchExecutionStatus,
    SearchIdempotencyConflict,
    SearchPath,
    SearchStartError,
    SearchStartRequest,
    TerminalSearchStatus,
    WebCandidateResult,
)


class SearchModuleError(SearchStartError):
    """Feature 8 search module unavailable or failed."""


class WebProviderFailure(SearchStartError):
    """Feature 1 web tool failed; distinct from empty or invalid web results."""


class WebRecipeFallbackPort(Protocol):
    def search_web_recipes(
        self, dish_query: str
    ) -> Sequence[RawWebRecipeCandidate]:
        """Return raw extraction candidates; validation belongs to Feature 8."""


class UnknownCuisineError(SearchStartError):
    pass


def validate_cuisine_selection(
    cuisine_id: str | None,
    cuisine_snapshot_version: str | None,
    options: CuisineOptionsResponse,
) -> CuisineSelectionResult:
    if cuisine_id is None:
        return CuisineSelectionResult(
            status=CuisineValidationStatus.ANY,
            snapshot_version=options.snapshot_version,
            message="Cuisine filter is not applied.",
        )
    if not options.available or options.snapshot_version is None:
        return CuisineSelectionResult(
            status=CuisineValidationStatus.UNAVAILABLE,
            snapshot_version=None,
            message="Cuisine options are temporarily unavailable; use Any.",
        )
    if cuisine_snapshot_version != options.snapshot_version:
        return CuisineSelectionResult(
            status=CuisineValidationStatus.STALE,
            snapshot_version=options.snapshot_version,
            message="Cuisine options changed; list refreshed with Any preserved.",
        )
    if not any(option.cuisine_id == cuisine_id for option in options.cuisines):
        return CuisineSelectionResult(
            status=CuisineValidationStatus.INVALID,
            snapshot_version=options.snapshot_version,
            message="Selected cuisine is not available.",
        )
    return CuisineSelectionResult(
        status=CuisineValidationStatus.VALID,
        snapshot_version=options.snapshot_version,
        message="Cuisine filter applied.",
    )


SearchDispatchOverride = Callable[..., SearchExecutionResult]


class SearchApplication:
    """Typed search submission, auth/ownership, idempotency, and handoff."""

    def __init__(
        self,
        database_url: str,
        *,
        catalog: Feature8CatalogPort | None = None,
        dish_searcher: Callable[..., LocalDishSearchResponse] | None = None,
        web_fallback: WebRecipeFallbackPort | None = None,
        transient_store: TransientWebRecipeStore | None = None,
        web_admission: Callable[[str, str], bool] | None = None,
        dns_resolver: Callable[[str], Sequence[str]] | None = None,
        clock: Callable[[], datetime] | None = None,
        dispatch_override: SearchDispatchOverride | None = None,
    ) -> None:
        self._database_url = database_url
        self._catalog = catalog or SnapshotIngredientCatalogProvider(database_url)
        self._dish_searcher = dish_searcher or search_local_dishes
        self._web_fallback = web_fallback
        self._transient_store = transient_store or TransientWebRecipeStore()
        self._web_admission = web_admission
        self._dns_resolver = dns_resolver
        self._clock = clock or (lambda: datetime.now(UTC))
        self._dispatch_override = dispatch_override
        self._conversations = ConversationService(database_url, clock=self._clock)
        self._preferences = PreferenceService(database_url, clock=self._clock)

    @property
    def transient_store(self) -> TransientWebRecipeStore:
        return self._transient_store

    def cuisine_options(
        self, *, min_recipe_count: int = 5
    ) -> CuisineOptionsResponse:
        return list_eligible_cuisines(
            self._database_url, min_recipe_count=min_recipe_count
        )

    def submit(
        self,
        account_id: str,
        conversation_id: str,
        request: SearchStartRequest,
        *,
        idempotency_key: str,
        expected_preference_revision: int | None = None,
        persist_assistant_summary: bool = True,
        user_message_content: str | None = None,
    ) -> SearchExecutionResult:
        key = (idempotency_key or "").strip()
        if not key or len(key) > 128:
            raise ConversationValidationError("A valid idempotency key is required.")
        scope = f"search_submit:{conversation_id}"
        now = self._clock()
        request_payload = request.model_dump(mode="json")
        existing: dict[str, Any] | None = None
        claim = None
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor(row_factory=dict_row) as cursor:
                    cursor.execute(
                        """
                        SELECT conversation_id, preference_revision,
                               active_generation
                        FROM app_conversation
                        WHERE conversation_id = %s AND account_id = %s
                          AND deleted_at IS NULL
                        FOR UPDATE
                        """,
                        (conversation_id, account_id),
                    )
                    conversation = cursor.fetchone()
                    if conversation is None:
                        raise ConversationNotFoundError("Conversation not found.")
                    if (
                        expected_preference_revision is not None
                        and int(conversation["preference_revision"])
                        != expected_preference_revision
                    ):
                        raise PreferenceRevisionConflict(
                            "Preferences changed; refresh before searching."
                        )
                    cursor.execute(
                        """
                        SELECT diet, max_calories_per_serving, nutrition_goal,
                               revision
                        FROM app_conversation_preference
                        WHERE conversation_id = %s AND account_id = %s
                        """,
                        (conversation_id, account_id),
                    )
                    pref_row = cursor.fetchone()
                    pref_revision = (
                        int(pref_row["revision"]) if pref_row is not None else 0
                    )
                    cursor.execute(
                        """
                        SELECT status, request, response, operation
                        FROM app_idempotency
                        WHERE account_id = %s AND scope = %s
                          AND idempotency_key = %s
                        FOR UPDATE
                        """,
                        (account_id, scope, key),
                    )
                    existing = cursor.fetchone()
                    if existing is not None:
                        stored_request = dict(existing["request"] or {})
                        if stored_request.get("request") != request_payload:
                            raise SearchIdempotencyConflict(
                                "Idempotency key was already used for another request."
                            )
                        if existing["status"] == "completed" and existing["response"]:
                            return SearchExecutionResult.model_validate(
                                existing["response"]
                            )
                        if existing["status"] == "in_progress":
                            return SearchExecutionResult(
                                status=SearchExecutionStatus.IN_PROGRESS,
                                path=request.path,
                                query_id=stored_request.get("query_id"),
                                conversation_id=conversation_id,
                                account_id=account_id,
                                generation=int(stored_request.get("generation", 0)),
                                preference_revision=int(
                                    stored_request.get("preference_revision", pref_revision)
                                ),
                                snapshot_version=stored_request.get("snapshot_version"),
                                action="IN_PROGRESS",
                            )
                        # Failed prior attempt: retry the same logical search, keeping
                        # the persisted user turn and generation.
                        generation = int(stored_request["generation"])
                        query_id = str(stored_request["query_id"])
                        snapshot_version = stored_request.get("snapshot_version")
                        stored_pref_revision = int(
                            stored_request.get("preference_revision", pref_revision)
                        )
                        if stored_pref_revision != pref_revision:
                            raise PreferenceRevisionConflict(
                                "Preferences changed since this search failed; "
                                "start a new search."
                            )
                        cursor.execute(
                            """
                            UPDATE app_idempotency
                            SET status = 'in_progress', updated_at = %s
                            WHERE account_id = %s AND scope = %s
                              AND idempotency_key = %s
                            """,
                            (now, account_id, scope, key),
                        )
                    else:
                        generation = int(conversation["active_generation"]) + 1
                        query_id = f"query-{uuid.uuid4().hex[:20]}"
                        stored_pref_revision = pref_revision
                        snapshot_version = None
                        metadata = {
                            "path": request.path,
                            "idempotency_key": key,
                            "search_generation": generation,
                            "preference_revision": pref_revision,
                            "query_id": query_id,
                        }
                        if isinstance(request, IngredientSearchStartRequest):
                            content = request.ingredients_text.strip()
                            metadata["ingredient_names"] = list(
                                request.ingredient_names
                            )
                            metadata["cuisine_id"] = request.cuisine_id
                            metadata["cuisine_snapshot_version"] = (
                                request.cuisine_snapshot_version
                            )
                        else:
                            content = request.recipe_name
                        if (
                            user_message_content is not None
                            and user_message_content.strip()
                        ):
                            content = user_message_content.strip()[:4000]
                        cursor.execute(
                            """
                            UPDATE app_conversation
                            SET active_generation = %s,
                                updated_at = %s
                            WHERE conversation_id = %s AND account_id = %s
                            """,
                            (generation, now, conversation_id, account_id),
                        )
                        cursor.execute(
                            """
                            INSERT INTO app_message (
                                message_id, conversation_id, account_id, role,
                                content, metadata, created_at
                            ) VALUES (%s, %s, %s, 'user', %s, %s::jsonb, %s)
                            """,
                            (
                                f"msg-{uuid.uuid4().hex[:20]}",
                                conversation_id,
                                account_id,
                                content,
                                json.dumps(metadata),
                                now,
                            ),
                        )
                        stored_request = {
                            "path": request.path,
                            "request": request_payload,
                            "generation": generation,
                            "query_id": query_id,
                            "preference_revision": pref_revision,
                            "snapshot_version": snapshot_version,
                            "idempotency_key": key,
                        }
                        cursor.execute(
                            """
                            INSERT INTO app_idempotency (
                                account_id, scope, idempotency_key, operation,
                                status, request, created_at, updated_at
                            ) VALUES (%s, %s, %s, %s, 'in_progress', %s::jsonb, %s, %s)
                            """,
                            (
                                account_id,
                                scope,
                                key,
                                f"search:{request.path}",
                                json.dumps(stored_request),
                                now,
                                now,
                            ),
                        )
                    preferences = PreferenceState(
                        conversation_id=conversation_id,
                        diet=DietPreference(pref_row["diet"])
                        if pref_row is not None
                        else DietPreference.ANY,
                        max_calories_per_serving=(
                            pref_row["max_calories_per_serving"]
                            if pref_row is not None
                            else None
                        ),
                        nutrition_goal=(
                            pref_row["nutrition_goal"]
                            if pref_row is not None
                            else None
                        ),
                        revision=stored_pref_revision,
                    )
                conn.commit()
        except (PreferenceRevisionConflict, ConversationNotFoundError, SearchStartError):
            raise
        except psycopg.Error as exc:
            raise SearchDispatchError(
                "Unable to record search before dispatch; no search was sent."
            ) from exc

        try:
            if self._dispatch_override is not None:
                result = self._dispatch_override(
                    account_id=account_id,
                    conversation_id=conversation_id,
                    request=request,
                    generation=generation,
                    query_id=query_id,
                    preferences=preferences,
                    idempotency_key=key,
                )
            else:
                result = self._dispatch(
                    account_id=account_id,
                    conversation_id=conversation_id,
                    request=request,
                    generation=generation,
                    query_id=query_id,
                    preferences=preferences,
                )
        except Exception as exc:  # module failure stays distinct from no-match
            result = SearchExecutionResult(
                status=SearchExecutionStatus.FAILED,
                terminal_status=TerminalSearchStatus.FAILED,
                path=request.path,
                query_id=query_id,
                conversation_id=conversation_id,
                account_id=account_id,
                generation=generation,
                preference_revision=preferences.revision,
                action="SHOW_FAILURE",
                error_message="Recipe search is temporarily unavailable. Please retry.",
            )
        if result.status is SearchExecutionStatus.COMPLETED:
            result = self._finalize_completed(
                result,
                key=key,
                scope=scope,
                stored_request=stored_request,
                persist_assistant_summary=persist_assistant_summary,
            )
        else:
            self._record_failure(
                result,
                key=key,
                scope=scope,
                stored_request=stored_request,
            )
        return result

    def _dispatch(
        self,
        *,
        account_id: str,
        conversation_id: str,
        request: SearchStartRequest,
        generation: int,
        query_id: str,
        preferences: PreferenceState,
    ) -> SearchExecutionResult:
        if isinstance(request, IngredientSearchStartRequest):
            return self._dispatch_ingredients(
                account_id=account_id,
                conversation_id=conversation_id,
                request=request,
                generation=generation,
                query_id=query_id,
                preferences=preferences,
            )
        return self._dispatch_dish(
            account_id=account_id,
            conversation_id=conversation_id,
            request=request,
            generation=generation,
            query_id=query_id,
            preferences=preferences,
        )

    def _dispatch_ingredients(
        self,
        *,
        account_id: str,
        conversation_id: str,
        request: IngredientSearchStartRequest,
        generation: int,
        query_id: str,
        preferences: PreferenceState,
    ) -> SearchExecutionResult:
        criteria = preferences.criteria()
        if request.cuisine_id is not None:
            options = self.cuisine_options()
            check = validate_cuisine_selection(
                request.cuisine_id,
                request.cuisine_snapshot_version,
                options,
            )
            if check.status is CuisineValidationStatus.STALE:
                return SearchExecutionResult(
                    status=SearchExecutionStatus.COMPLETED,
                    terminal_status=TerminalSearchStatus.STALE,
                    path=SearchPath.INGREDIENTS,
                    query_id=query_id,
                    conversation_id=conversation_id,
                    account_id=account_id,
                    generation=generation,
                    preference_revision=preferences.revision,
                    snapshot_version=check.snapshot_version,
                    action="REFRESH_CUISINE_OPTIONS",
                    error_message=check.message,
                )
            if check.status in {
                CuisineValidationStatus.INVALID,
                CuisineValidationStatus.UNAVAILABLE,
            }:
                return SearchExecutionResult(
                    status=SearchExecutionStatus.COMPLETED,
                    terminal_status=(
                        TerminalSearchStatus.VALIDATION_ERROR
                        if check.status is CuisineValidationStatus.INVALID
                        else TerminalSearchStatus.UNAVAILABLE
                    ),
                    path=SearchPath.INGREDIENTS,
                    query_id=query_id,
                    conversation_id=conversation_id,
                    account_id=account_id,
                    generation=generation,
                    preference_revision=preferences.revision,
                    snapshot_version=check.snapshot_version,
                    action="CORRECT_CUISINE",
                    error_message=check.message,
                )

        query = IngredientCatalogQuery(
            ingredient_names=request.ingredient_names,
            cuisine_id=request.cuisine_id,
            cuisine_snapshot_version=request.cuisine_snapshot_version,
            preferences=criteria,
            preference_revision=preferences.revision,
            search_generation=str(generation),
        )
        try:
            catalog_response = self._catalog.query_ingredient_candidates(query)
        except Exception as exc:
            return SearchExecutionResult(
                status=SearchExecutionStatus.FAILED,
                terminal_status=TerminalSearchStatus.FAILED,
                path=SearchPath.INGREDIENTS,
                query_id=query_id,
                conversation_id=conversation_id,
                account_id=account_id,
                generation=generation,
                preference_revision=preferences.revision,
                action="SHOW_FAILURE",
                error_message="Recipe catalogue is temporarily unavailable.",
            )

        outcome = resolve_ingredient_search(catalog_response)
        recognized = tuple(
            item.canonical_name for item in catalog_response.recognized_ingredients
        )
        terminal = self._ingredient_terminal_status(catalog_response, outcome.action)

        proposal_id: str | None = None
        if terminal is TerminalSearchStatus.PREFERENCE_NO_MATCH:
            options: list[RelaxationOption] = []
            if preferences.diet is not DietPreference.ANY:
                options.append(
                    RelaxationOption(
                        kind=RelaxationOptionKind.CLEAR_DIET,
                        current_value=preferences.diet.value,
                        proposed_value=DietPreference.ANY.value,
                        label="Change diet filter to Any",
                        evidence_note="No local recipe meets the selected diet filter.",
                    )
                )
            if options:
                proposal_id = f"relax-{uuid.uuid4().hex[:16]}"
                meta = {
                    "proposal_id": proposal_id,
                    "options": [o.model_dump(mode="json") for o in options],
                    "path": SearchPath.INGREDIENTS.value,
                    "snapshot_version": catalog_response.snapshot_version or "",
                    "preference_revision": preferences.revision,
                    "search_generation": generation,
                }
                result = SearchExecutionResult(
                    status=SearchExecutionStatus.COMPLETED,
                    terminal_status=terminal,
                    path=SearchPath.INGREDIENTS,
                    query_id=query_id,
                    conversation_id=conversation_id,
                    account_id=account_id,
                    generation=generation,
                    preference_revision=preferences.revision,
                    snapshot_version=catalog_response.snapshot_version,
                    action=outcome.action.value,
                    ingredient_catalog_response=catalog_response,
                    ingredient_outcome=outcome,
                    recognized_ingredient_names=recognized,
                    relaxation_proposal_id=proposal_id,
                )
                result = result.model_copy(
                    update={"_pending_proposal_meta": meta}  # type: ignore[call-arg]
                )
                return result
            return SearchExecutionResult(
                status=SearchExecutionStatus.COMPLETED,
                terminal_status=terminal,
                path=SearchPath.INGREDIENTS,
                query_id=query_id,
                conversation_id=conversation_id,
                account_id=account_id,
                generation=generation,
                preference_revision=preferences.revision,
                snapshot_version=catalog_response.snapshot_version,
                action=outcome.action.value,
                ingredient_catalog_response=catalog_response,
                ingredient_outcome=outcome,
                recognized_ingredient_names=recognized,
            )

        return SearchExecutionResult(
            status=SearchExecutionStatus.COMPLETED,
            terminal_status=terminal,
            path=SearchPath.INGREDIENTS,
            query_id=query_id,
            conversation_id=conversation_id,
            account_id=account_id,
            generation=generation,
            preference_revision=preferences.revision,
            snapshot_version=catalog_response.snapshot_version,
            action=outcome.action.value,
            ingredient_catalog_response=catalog_response,
            ingredient_outcome=outcome,
            recognized_ingredient_names=recognized,
        )

    @staticmethod
    def _ingredient_terminal_status(
        response: CatalogResponse, action: IngredientSearchAction
    ) -> TerminalSearchStatus:
        if action is IngredientSearchAction.SHOW_UNAVAILABLE:
            return TerminalSearchStatus.UNAVAILABLE
        if action is IngredientSearchAction.REFRESH_CATALOGUE:
            return TerminalSearchStatus.STALE
        if action is IngredientSearchAction.ASK_TO_RELAX_PREFERENCE:
            return TerminalSearchStatus.PREFERENCE_NO_MATCH
        if action is IngredientSearchAction.REQUIRE_SIGN_IN:
            return TerminalSearchStatus.UNAVAILABLE
        if action in {
            IngredientSearchAction.CORRECT_INGREDIENTS,
        }:
            return TerminalSearchStatus.VALIDATION_ERROR
        if action in {
            IngredientSearchAction.SHOW_NO_MATCH,
            IngredientSearchAction.SHOW_OTHER_POSSIBILITIES,
        }:
            return TerminalSearchStatus.NO_MATCH
        if action is IngredientSearchAction.OFFER_CUISINE_BROADENING:
            return TerminalSearchStatus.NO_MATCH
        if action is IngredientSearchAction.SHOW_RESULTS:
            return TerminalSearchStatus.SUCCESS
        if response.status in {
            CatalogStatus.NO_MATCH,
            CatalogStatus.SUCCESS,
        }:
            return TerminalSearchStatus.NO_MATCH
        return TerminalSearchStatus.UNAVAILABLE

    def _dispatch_dish(
        self,
        *,
        account_id: str,
        conversation_id: str,
        request: RecipeNameSearchStartRequest,
        generation: int,
        query_id: str,
        preferences: PreferenceState,
    ) -> SearchExecutionResult:
        criteria = preferences.criteria()
        try:
            dish_response = self._dish_searcher(
                self._database_url,
                request.recipe_name,
                preferences=criteria,
            )
        except Exception:
            return SearchExecutionResult(
                status=SearchExecutionStatus.FAILED,
                terminal_status=TerminalSearchStatus.FAILED,
                path=SearchPath.RECIPE_NAME,
                query_id=query_id,
                conversation_id=conversation_id,
                account_id=account_id,
                generation=generation,
                preference_revision=preferences.revision,
                action="SHOW_FAILURE",
                error_message="Recipe catalogue is temporarily unavailable.",
            )

        if dish_response.status is DishSearchStatus.SUCCESS:
            return SearchExecutionResult(
                status=SearchExecutionStatus.COMPLETED,
                terminal_status=TerminalSearchStatus.SUCCESS,
                path=SearchPath.RECIPE_NAME,
                query_id=query_id,
                conversation_id=conversation_id,
                account_id=account_id,
                generation=generation,
                preference_revision=preferences.revision,
                snapshot_version=dish_response.snapshot_version,
                action="SHOW_RESULTS",
                dish_response=dish_response,
            )

        if dish_response.status is DishSearchStatus.PREFERENCE_NO_MATCH:
            options: list[RelaxationOption] = []
            if preferences.diet is not DietPreference.ANY:
                options.append(
                    RelaxationOption(
                        kind=RelaxationOptionKind.CLEAR_DIET,
                        current_value=preferences.diet.value,
                        proposed_value=DietPreference.ANY.value,
                        label="Change diet filter to Any",
                        evidence_note="A local dish exists but does not meet the diet filter.",
                    )
                )
            if (
                preferences.max_calories_per_serving is not None
                and dish_response.lowest_verified_relaxation_calories is not None
                and dish_response.lowest_verified_relaxation_calories
                > preferences.max_calories_per_serving
            ):
                options.append(
                    RelaxationOption(
                        kind=RelaxationOptionKind.RAISE_CALORIES,
                        current_value=preferences.max_calories_per_serving,
                        proposed_value=dish_response.lowest_verified_relaxation_calories,
                        label=(
                            "Raise calorie limit to "
                            f"{dish_response.lowest_verified_relaxation_calories} kcal"
                        ),
                        evidence_note=(
                            "Suggested from the lowest verified calorie value "
                            "among nearby candidates satisfying other strict filters."
                        ),
                    )
                )
            proposal_id = None
            meta = None
            if options:
                proposal_id = f"relax-{uuid.uuid4().hex[:16]}"
                meta = {
                    "proposal_id": proposal_id,
                    "options": [o.model_dump(mode="json") for o in options],
                    "path": SearchPath.RECIPE_NAME.value,
                    "snapshot_version": dish_response.snapshot_version or "",
                    "preference_revision": preferences.revision,
                    "search_generation": generation,
                }
            result = SearchExecutionResult(
                status=SearchExecutionStatus.COMPLETED,
                terminal_status=TerminalSearchStatus.PREFERENCE_NO_MATCH,
                path=SearchPath.RECIPE_NAME,
                query_id=query_id,
                conversation_id=conversation_id,
                account_id=account_id,
                generation=generation,
                preference_revision=preferences.revision,
                snapshot_version=dish_response.snapshot_version,
                action="ASK_TO_RELAX_PREFERENCE",
                dish_response=dish_response,
                relaxation_proposal_id=proposal_id,
            )
            if meta is not None:
                return result.model_copy(
                    update={"_pending_proposal_meta": meta}  # type: ignore[call-arg]
                )
            return result

        if dish_response.status is DishSearchStatus.VALIDATION_ERROR:
            return SearchExecutionResult(
                status=SearchExecutionStatus.COMPLETED,
                terminal_status=TerminalSearchStatus.VALIDATION_ERROR,
                path=SearchPath.RECIPE_NAME,
                query_id=query_id,
                conversation_id=conversation_id,
                account_id=account_id,
                generation=generation,
                preference_revision=preferences.revision,
                snapshot_version=dish_response.snapshot_version,
                action="CORRECT_RECIPE_NAME",
                dish_response=dish_response,
                error_message="Enter a recipe name to search.",
            )
        if dish_response.status is DishSearchStatus.UNAVAILABLE:
            return SearchExecutionResult(
                status=SearchExecutionStatus.FAILED,
                terminal_status=TerminalSearchStatus.FAILED,
                path=SearchPath.RECIPE_NAME,
                query_id=query_id,
                conversation_id=conversation_id,
                account_id=account_id,
                generation=generation,
                preference_revision=preferences.revision,
                snapshot_version=dish_response.snapshot_version,
                action="SHOW_FAILURE",
                dish_response=dish_response,
                error_message="Recipe catalogue is temporarily unavailable.",
            )

        # Genuine local miss: only here may the single admitted web fallback run.
        return self._dispatch_web_fallback(
            account_id=account_id,
            conversation_id=conversation_id,
            request=request,
            generation=generation,
            query_id=query_id,
            preferences=preferences,
            dish_response=dish_response,
        )

    def _dispatch_web_fallback(
        self,
        *,
        account_id: str,
        conversation_id: str,
        request: RecipeNameSearchStartRequest,
        generation: int,
        query_id: str,
        preferences: PreferenceState,
        dish_response: LocalDishSearchResponse,
    ) -> SearchExecutionResult:
        snapshot_version = dish_response.snapshot_version
        base = dict(
            status=SearchExecutionStatus.COMPLETED,
            path=SearchPath.RECIPE_NAME,
            query_id=query_id,
            conversation_id=conversation_id,
            account_id=account_id,
            generation=generation,
            preference_revision=preferences.revision,
            snapshot_version=snapshot_version,
            dish_response=dish_response,
        )
        if self._web_fallback is None:
            return SearchExecutionResult(
                **base,
                terminal_status=TerminalSearchStatus.WEB_FALLBACK_UNAVAILABLE,
                action="SHOW_NO_MATCH",
            )
        if self._web_admission is None or not self._web_admission(
            account_id, conversation_id
        ):
            return SearchExecutionResult(
                **base,
                terminal_status=TerminalSearchStatus.WEB_FALLBACK_UNAVAILABLE,
                action="SHOW_WEB_UNAVAILABLE",
            )
        try:
            raw_candidates = tuple(
                self._web_fallback.search_web_recipes(request.recipe_name)
            )
        except Exception:
            return SearchExecutionResult(
                **base,
                terminal_status=TerminalSearchStatus.WEB_PROVIDER_FAILURE,
                action="SHOW_WEB_FAILURE",
            )
        if not raw_candidates:
            return SearchExecutionResult(
                **base,
                terminal_status=TerminalSearchStatus.WEB_NO_RESULTS,
                action="SHOW_NO_MATCH",
            )

        web_results: list[WebCandidateResult] = []
        rejected = 0
        criteria = preferences.criteria()
        strict_preferences_active = (
            preferences.diet is not DietPreference.ANY
            or preferences.max_calories_per_serving is not None
        )
        for raw in raw_candidates:
            try:
                outcome = process_and_store_web_candidate(
                    self._database_url,
                    raw,
                    transient_store=self._transient_store,
                    now=self._clock(),
                    dns_resolver=self._dns_resolver,
                )
            except RecipeDataError:
                rejected += 1
                continue
            if (
                outcome.disposition is WebRecipeDisposition.REJECTED
                or outcome.recipe is None
            ):
                rejected += 1
                continue
            recipe = outcome.recipe
            passes_strict, _evidence = evaluate_preference_eligibility(
                raw_diet="",
                nutrition=recipe.nutrition,
                preferences=criteria,
                snapshot_version=f"web:{recipe.web_recipe_id}",
            )
            if strict_preferences_active:
                passes_strict = False
            web_results.append(
                WebCandidateResult(
                    recipe=recipe,
                    cache_key=outcome.cache_key,
                    transient_ref=outcome.transient_ref,
                    unverified=strict_preferences_active or not passes_strict,
                    preference_failure_reason=(
                        "Web nutrition/diet data is unverified and cannot meet "
                        "active strict filters."
                        if (strict_preferences_active or not passes_strict)
                        else None
                    ),
                )
            )
        if not web_results:
            return SearchExecutionResult(
                **base,
                terminal_status=TerminalSearchStatus.WEB_INVALID_EXTRACTION,
                action="SHOW_WEB_FAILURE",
            )
        return SearchExecutionResult(
            **base,
            terminal_status=TerminalSearchStatus.SUCCESS,
            action="SHOW_OTHER_POSSIBILITIES"
            if all(item.unverified for item in web_results)
            else "SHOW_RESULTS",
            web_candidates=tuple(web_results),
        )

    def _finalize_completed(
        self,
        result: SearchExecutionResult,
        *,
        key: str,
        scope: str,
        stored_request: dict[str, Any],
        persist_assistant_summary: bool = True,
    ) -> SearchExecutionResult:
        now = self._clock()
        meta = getattr(result, "_pending_proposal_meta", None)
        clean_result = result.model_copy(
            update={
                "snapshot_version": result.snapshot_version
            }
        )
        # Strip any internal pending-proposal marker before serialization.
        dumped = clean_result.model_dump(mode="json")
        dumped.pop("_pending_proposal_meta", None)
        clean_result = SearchExecutionResult.model_validate(dumped)
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor(row_factory=dict_row) as cursor:
                    cursor.execute(
                        """
                        UPDATE app_conversation
                        SET active_search = %s::jsonb, updated_at = %s
                        WHERE conversation_id = %s AND account_id = %s
                          AND active_generation = %s
                        """,
                        (
                            json.dumps(
                                {
                                    "query_id": clean_result.query_id,
                                    "path": clean_result.path.value,
                                    "generation": clean_result.generation,
                                    "preference_revision": clean_result.preference_revision,
                                    "snapshot_version": clean_result.snapshot_version,
                                    "terminal_status": clean_result.terminal_status.value
                                    if clean_result.terminal_status
                                    else None,
                                    "request": stored_request.get("request"),
                                }
                            ),
                            now,
                            clean_result.conversation_id,
                            clean_result.account_id,
                            clean_result.generation,
                        ),
                    )
                    cursor.execute(
                        """
                        UPDATE app_idempotency
                        SET status = 'completed', response = %s::jsonb,
                            request = jsonb_set(
                                COALESCE(request, '{}'::jsonb),
                                '{snapshot_version}',
                                COALESCE(%s::jsonb, 'null'::jsonb),
                                TRUE
                            ),
                            updated_at = %s
                        WHERE account_id = %s AND scope = %s
                          AND idempotency_key = %s AND status = 'in_progress'
                        RETURNING idempotency_key
                        """,
                        (
                            json.dumps(dumped),
                            json.dumps(clean_result.snapshot_version),
                            now,
                            clean_result.account_id,
                            scope,
                            key,
                        ),
                    )
                    won = cursor.fetchone()
                    if won is None:
                        cursor.execute(
                            """
                            SELECT response FROM app_idempotency
                            WHERE account_id = %s AND scope = %s
                              AND idempotency_key = %s
                            """,
                            (clean_result.account_id, scope, key),
                        )
                        row = cursor.fetchone()
                        if row is not None and row["response"]:
                            return SearchExecutionResult.model_validate(
                                row["response"]
                            )
                    # Assistant message persisted atomically with completion.
                    cursor.execute(
                        """
                        SELECT 1 FROM app_message
                        WHERE conversation_id = %s AND account_id = %s
                          AND role = 'assistant'
                          AND metadata->>'idempotency_key' = %s
                        """,
                        (clean_result.conversation_id, clean_result.account_id, key),
                    )
                    if persist_assistant_summary and cursor.fetchone() is None:
                        summary = self._assistant_summary(clean_result)
                        cursor.execute(
                            """
                            INSERT INTO app_message (
                                message_id, conversation_id, account_id, role,
                                content, metadata, created_at
                            ) VALUES (%s, %s, %s, 'assistant', %s, %s::jsonb, %s)
                            """,
                            (
                                f"msg-{uuid.uuid4().hex[:20]}",
                                clean_result.conversation_id,
                                clean_result.account_id,
                                summary,
                                json.dumps(
                                    {
                                        "idempotency_key": key,
                                        "search_generation": clean_result.generation,
                                        "preference_revision": clean_result.preference_revision,
                                        "query_id": clean_result.query_id,
                                        "terminal_status": clean_result.terminal_status.value
                                        if clean_result.terminal_status
                                        else None,
                                    }
                                ),
                                now,
                            ),
                        )
                    if clean_result.query_id is not None:
                        cursor.execute(
                            """
                            INSERT INTO app_search_result_state (
                                query_id, account_id, conversation_id, generation,
                                payload, created_at, updated_at
                            ) VALUES (%s, %s, %s, %s, %s::jsonb, %s, %s)
                            ON CONFLICT (query_id) DO UPDATE SET
                                payload = EXCLUDED.payload,
                                generation = EXCLUDED.generation,
                                updated_at = EXCLUDED.updated_at
                            """,
                            (
                                clean_result.query_id,
                                clean_result.account_id,
                                clean_result.conversation_id,
                                clean_result.generation,
                                json.dumps(dumped),
                                now,
                                now,
                            ),
                        )
                    if meta is not None and clean_result.relaxation_proposal_id:
                        cursor.execute(
                            """
                            INSERT INTO app_relaxation_proposal (
                                proposal_id, account_id, conversation_id,
                                preference_revision, search_generation,
                                snapshot_version, path, options, status,
                                created_at, updated_at
                            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb,
                                      'open', %s, %s)
                            ON CONFLICT (proposal_id) DO NOTHING
                            """,
                            (
                                meta["proposal_id"],
                                clean_result.account_id,
                                clean_result.conversation_id,
                                int(meta["preference_revision"]),
                                int(meta["search_generation"]),
                                meta["snapshot_version"],
                                meta["path"],
                                json.dumps(meta["options"]),
                                now,
                                now,
                            ),
                        )
                conn.commit()
        except psycopg.Error as exc:
            raise SearchDispatchError(
                "Search finished but could not be recorded; retry with the same key."
            ) from exc
        return clean_result

    def _record_failure(
        self,
        result: SearchExecutionResult,
        *,
        key: str,
        scope: str,
        stored_request: dict[str, Any],
    ) -> None:
        now = self._clock()
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor() as cursor:
                    cursor.execute(
                        """
                        UPDATE app_idempotency
                        SET status = 'failed', response = %s::jsonb, updated_at = %s
                        WHERE account_id = %s AND scope = %s
                          AND idempotency_key = %s AND status = 'in_progress'
                        """,
                        (
                            result.model_dump_json(),
                            now,
                            result.account_id,
                            scope,
                            key,
                        ),
                    )
                conn.commit()
        except psycopg.Error:
            # The search did not complete; caller still gets the bounded failure.
            return

    @staticmethod
    def _assistant_summary(result: SearchExecutionResult) -> str:
        status = result.terminal_status
        if status is TerminalSearchStatus.SUCCESS:
            if result.web_candidates:
                return "I found validated web recipe candidates. See the results list."
            return "I found matching recipes. See the results list."
        if status is TerminalSearchStatus.NO_MATCH:
            return "No recipes matched the current request."
        if status is TerminalSearchStatus.PREFERENCE_NO_MATCH:
            return "No local recipe meets the current strict filters."
        if status is TerminalSearchStatus.STALE:
            return "The catalogue changed. Refresh your selection and try again."
        if status is TerminalSearchStatus.WEB_PROVIDER_FAILURE:
            return "The web recipe provider is temporarily unavailable."
        if status is TerminalSearchStatus.WEB_NO_RESULTS:
            return "No web recipes were found for that dish."
        if status is TerminalSearchStatus.WEB_INVALID_EXTRACTION:
            return "Web results could not be validated as a recipe."
        if status is TerminalSearchStatus.WEB_FALLBACK_UNAVAILABLE:
            return "No local match was found and web fallback is unavailable."
        if status is TerminalSearchStatus.VALIDATION_ERROR:
            return "Please correct the search input."
        return "Recipe search is temporarily unavailable. Please retry."

    def get_active_search(
        self, account_id: str, conversation_id: str
    ) -> dict[str, Any] | None:
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor(row_factory=dict_row) as cursor:
                    cursor.execute(
                        """
                        SELECT active_search FROM app_conversation
                        WHERE conversation_id = %s AND account_id = %s
                          AND deleted_at IS NULL
                        """,
                        (conversation_id, account_id),
                    )
                    row = cursor.fetchone()
        except psycopg.Error as exc:
            raise SearchDispatchError("Unable to load active search state.") from exc
        if row is None:
            raise ConversationNotFoundError("Conversation not found.")
        active = row["active_search"]
        return dict(active) if isinstance(active, dict) else None

    def get_result(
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
            raise SearchDispatchError("Unable to load search results.") from exc
        if row is None:
            raise ConversationNotFoundError("Search result not found.")
        return SearchExecutionResult.model_validate(row["payload"])

    def get_relaxation_proposal(
        self, account_id: str, conversation_id: str, proposal_id: str
    ) -> RelaxationProposal:
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor(row_factory=dict_row) as cursor:
                    cursor.execute(
                        """
                        SELECT proposal_id, conversation_id, preference_revision,
                               search_generation, snapshot_version, path, options,
                               status
                        FROM app_relaxation_proposal
                        WHERE proposal_id = %s AND account_id = %s
                          AND conversation_id = %s
                        """,
                        (proposal_id, account_id, conversation_id),
                    )
                    row = cursor.fetchone()
        except psycopg.Error as exc:
            raise SearchDispatchError("Unable to load relaxation proposal.") from exc
        if row is None:
            raise ConversationNotFoundError("Relaxation proposal not found.")
        return RelaxationProposal(
            proposal_id=row["proposal_id"],
            conversation_id=row["conversation_id"],
            preference_revision=int(row["preference_revision"]),
            search_generation=int(row["search_generation"]),
            snapshot_version=row["snapshot_version"],
            path=SearchPath(row["path"]),
            options=tuple(
                RelaxationOption.model_validate(option) for option in row["options"]
            ),
            status=row["status"],
        )

    def decline_relaxation(
        self, account_id: str, conversation_id: str, proposal_id: str
    ) -> RelaxationProposal:
        now = self._clock()
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor() as cursor:
                    cursor.execute(
                        """
                        UPDATE app_relaxation_proposal
                        SET status = 'declined', updated_at = %s
                        WHERE proposal_id = %s AND account_id = %s
                          AND conversation_id = %s AND status = 'open'
                        """,
                        (now, proposal_id, account_id, conversation_id),
                    )
                conn.commit()
        except psycopg.Error as exc:
            raise SearchDispatchError("Unable to update relaxation proposal.") from exc
        return self.get_relaxation_proposal(
            account_id, conversation_id, proposal_id
        )

    def confirm_relaxation(
        self,
        account_id: str,
        conversation_id: str,
        confirmation: RelaxationConfirmation,
    ) -> PreferenceState:
        now = self._clock()
        try:
            with psycopg.connect(self._database_url, connect_timeout=5) as conn:
                ensure_app_schema(conn)
                with conn.cursor(row_factory=dict_row) as cursor:
                    cursor.execute(
                        """
                        SELECT conversation_id, active_generation,
                               preference_revision
                        FROM app_conversation
                        WHERE conversation_id = %s AND account_id = %s
                          AND deleted_at IS NULL
                        FOR UPDATE
                        """,
                        (conversation_id, account_id),
                    )
                    conversation = cursor.fetchone()
                    if conversation is None:
                        raise ConversationNotFoundError("Conversation not found.")
                    cursor.execute(
                        """
                        SELECT proposal_id, conversation_id, preference_revision,
                               search_generation, snapshot_version, path, options,
                               status
                        FROM app_relaxation_proposal
                        WHERE proposal_id = %s AND account_id = %s
                          AND conversation_id = %s
                        FOR UPDATE
                        """,
                        (confirmation.proposal_id, account_id, conversation_id),
                    )
                    proposal = cursor.fetchone()
                    if proposal is None or proposal["status"] != "open":
                        raise PreferenceRevisionConflict(
                            "Relaxation proposal is no longer available."
                        )
                    if int(proposal["preference_revision"]) != confirmation.expected_preference_revision:
                        raise PreferenceRevisionConflict(
                            "Preferences changed since the proposal."
                        )
                    if int(conversation["preference_revision"]) != confirmation.expected_preference_revision:
                        raise PreferenceRevisionConflict(
                            "Preferences changed since the proposal."
                        )
                    if int(proposal["search_generation"]) != confirmation.expected_generation:
                        raise PreferenceRevisionConflict(
                            "A newer search superseded this proposal."
                        )
                    if int(conversation["active_generation"]) != confirmation.expected_generation:
                        raise PreferenceRevisionConflict(
                            "A newer search superseded this proposal."
                        )
                    if proposal["snapshot_version"] != confirmation.expected_snapshot_version:
                        raise PreferenceRevisionConflict(
                            "Catalogue snapshot changed since the proposal."
                        )
                    cursor.execute(
                        "SELECT snapshot_version FROM active_snapshot_pointer WHERE slot = 'active'"
                    )
                    active = cursor.fetchone()
                    active_snapshot = (
                        str(active["snapshot_version"]) if active is not None else None
                    )
                    if active_snapshot != proposal["snapshot_version"]:
                        raise PreferenceRevisionConflict(
                            "Catalogue snapshot changed since the proposal."
                        )
                    option_rows = proposal["options"] or []
                    selected = next(
                        (
                            RelaxationOption.model_validate(opt)
                            for opt in option_rows
                            if opt.get("kind") == confirmation.option_kind.value
                        ),
                        None,
                    )
                    if selected is None:
                        raise PreferenceRevisionConflict(
                            "Requested relaxation was not offered."
                        )
                    cursor.execute(
                        """
                        SELECT diet, max_calories_per_serving, nutrition_goal,
                               revision
                        FROM app_conversation_preference
                        WHERE conversation_id = %s AND account_id = %s
                        FOR UPDATE
                        """,
                        (conversation_id, account_id),
                    )
                    pref_row = cursor.fetchone()
                    current = (
                        PreferenceState(conversation_id=conversation_id)
                        if pref_row is None
                        else PreferenceState(
                            conversation_id=conversation_id,
                            diet=DietPreference(pref_row["diet"]),
                            max_calories_per_serving=pref_row["max_calories_per_serving"],
                            nutrition_goal=pref_row["nutrition_goal"],
                            revision=int(pref_row["revision"]),
                        )
                    )
                    if current.revision != confirmation.expected_preference_revision:
                        raise PreferenceRevisionConflict(
                            "Preferences changed since the proposal."
                        )
                    if confirmation.option_kind is RelaxationOptionKind.CLEAR_DIET:
                        update = PreferenceUpdate(
                            clear_fields=(PreferenceField.DIET,)
                        )
                    else:
                        if not isinstance(selected.proposed_value, int):
                            raise PreferenceRevisionConflict(
                                "Invalid calorie relaxation evidence."
                            )
                        update = PreferenceUpdate(
                            max_calories_per_serving=selected.proposed_value
                        )
                    merged = merge_preferences(current, update)
                    new_revision = current.revision + 1
                    cursor.execute(
                        """
                        INSERT INTO app_conversation_preference (
                            conversation_id, account_id, diet,
                            max_calories_per_serving, nutrition_goal, revision,
                            updated_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (conversation_id) DO UPDATE SET
                            diet = EXCLUDED.diet,
                            max_calories_per_serving = EXCLUDED.max_calories_per_serving,
                            nutrition_goal = EXCLUDED.nutrition_goal,
                            revision = EXCLUDED.revision,
                            updated_at = EXCLUDED.updated_at
                        """,
                        (
                            conversation_id,
                            account_id,
                            merged.diet.value,
                            merged.max_calories_per_serving,
                            merged.nutrition_goal.value
                            if merged.nutrition_goal is not None
                            else None,
                            new_revision,
                            now,
                        ),
                    )
                    cursor.execute(
                        """
                        UPDATE app_relaxation_proposal
                        SET status = 'confirmed', updated_at = %s
                        WHERE proposal_id = %s
                        """,
                        (now, confirmation.proposal_id),
                    )
                    cursor.execute(
                        """
                        UPDATE app_conversation
                        SET preference_revision = %s, updated_at = %s
                        WHERE conversation_id = %s AND account_id = %s
                        """,
                        (new_revision, now, conversation_id, account_id),
                    )
                conn.commit()
        except (PreferenceRevisionConflict, ConversationNotFoundError):
            raise
        except psycopg.Error as exc:
            raise SearchDispatchError(
                "Unable to save confirmed preference change."
            ) from exc
        return PreferenceState(
            conversation_id=conversation_id,
            diet=merged.diet,
            max_calories_per_serving=merged.max_calories_per_serving,
            nutrition_goal=merged.nutrition_goal,
            revision=new_revision,
            updated_at=now,
        )

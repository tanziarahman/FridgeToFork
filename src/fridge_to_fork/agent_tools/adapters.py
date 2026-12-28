"""Feature 10 real tool adapters delegating to owning feature modules.

Adapters contain no direct database queries or provider calls of their own;
each delegates to the owning Feature 1/3/4/5/7/8/9 service or read model.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any, Callable, Mapping, Sequence

from pydantic import BaseModel

from ..conversations.service import ConversationNotFoundError
from ..ingredient_search.contracts import (
    CatalogResponse,
    CatalogStatus,
    IngredientCatalogQuery,
)
from ..ingredient_search.outcomes import (
    IngredientSearchAction,
    resolve_ingredient_search,
)
from ..preferences.service import PreferenceService, PreferenceState
from ..recipe_data.dish_search import DishSearchStatus, search_local_dishes
from ..recipe_data.errors import RecipeDataError
from ..recipe_data.ingredient_catalog import (
    CuisineOptionsResponse,
    SnapshotIngredientCatalogProvider,
    list_eligible_cuisines,
)
from ..recipe_data.nutrition import evaluate_preference_eligibility
from ..recipe_data.roles import load_recipe_roles
from ..recipe_data.web_recipes import (
    RawWebRecipeCandidate,
    TransientWebRecipeStore,
    WebRecipeDisposition,
    process_and_store_web_candidate,
    sanitize_untrusted_text,
    validate_external_https_url,
)
from ..recipes.service import (
    DetailStorageError,
    DetailUnavailableError,
    DetailValidationError,
    RecipeDetailService,
    SelectionExpiredError,
    SelectionHandleService,
    SelectionNotFoundError,
)
from ..search_results.service import ResultsService
from ..search_start.contracts import (
    SearchExecutionResult,
    SearchExecutionStatus,
    SearchPath,
    TerminalSearchStatus,
    WebCandidateResult,
)
from ..search_start.service import validate_cuisine_selection
from .contracts import (
    MAX_TOOL_RESULT_BYTES,
    CompareIngredientsArgs,
    FindArticlesArgs,
    FindByDishArgs,
    FindByIngredientsArgs,
    FindRecipeWebArgs,
    FindVideosArgs,
    GetEssentialOptionalArgs,
    GetRecipeArgs,
    RequestEnvelope,
    RevisionRef,
    SuggestSubstituteArgs,
    ToolName,
    ToolResult,
    ToolStatus,
)

MAX_RELATED_LINKS_PER_TYPE = 2
MAX_RELATED_URL_LENGTH = 2048


class WebRecipeSearchPort:
    def search_web_recipes(
        self, dish_query: str
    ) -> Sequence[RawWebRecipeCandidate]: ...


def _tool_result(
    tool: ToolName,
    envelope: RequestEnvelope,
    status: ToolStatus,
    *,
    data: dict[str, Any] | None = None,
    reason: str | None = None,
    revision_ref: RevisionRef | None = None,
) -> ToolResult:
    return ToolResult(
        tool=tool,
        status=status,
        data=data if status is ToolStatus.SUCCESS else None,
        reason=reason if status is not ToolStatus.SUCCESS else None,
        revision_ref=revision_ref
        or RevisionRef(
            preference_revision=envelope.preference_revision,
            generation=envelope.generation,
            query_id=envelope.query_id,
        ),
    )


class AgentToolAdapters:
    """Maps the nine allow-listed tool contracts onto owning-feature boundaries."""

    def __init__(
        self,
        database_url: str,
        *,
        web_fallback: WebRecipeSearchPort | None = None,
        web_admission: Callable[[str, str], bool] | None = None,
        transient_store: TransientWebRecipeStore | None = None,
        related_tools: Any | None = None,
        dns_resolver: Callable[[str], Sequence[str]] | None = None,
        catalog: Any | None = None,
        dish_searcher: Callable[..., Any] | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._database_url = database_url
        self._web_fallback = web_fallback
        self._web_admission = web_admission
        self._transient_store = transient_store or TransientWebRecipeStore()
        self._related_tools = related_tools
        self._dns_resolver = dns_resolver
        self._clock = clock or (lambda: datetime.now(UTC))
        self._relaxation_hints: dict[str, dict[str, Any]] = {}
        self._offloaded_search_results: dict[str, dict[str, Any]] = {}
        self._preferences = PreferenceService(database_url, clock=self._clock)
        self._catalog = catalog or SnapshotIngredientCatalogProvider(database_url)
        self._dish_searcher = dish_searcher or search_local_dishes
        self._handles = SelectionHandleService(database_url, clock=self._clock)
        self._details = RecipeDetailService(
            database_url,
            handle_service=self._handles,
            transient_store=self._transient_store,
            related_tools=None,
            dns_resolver=dns_resolver,
            clock=self._clock,
        )
        self._results = ResultsService(database_url, clock=self._clock)

    @property
    def transient_store(self) -> TransientWebRecipeStore:
        return self._transient_store

    @property
    def results(self) -> ResultsService:
        return self._results

    @property
    def selection_handles(self) -> SelectionHandleService:
        return self._handles

    def pop_relaxation_hint(self, query_id: str | None) -> dict[str, Any] | None:
        if not query_id:
            return None
        return self._relaxation_hints.pop(query_id, None)

    def pop_search_result(self, query_id: str | None) -> dict[str, Any] | None:
        if not query_id:
            return None
        return self._offloaded_search_results.pop(query_id, None)

    def _search_result_data(
        self,
        envelope: RequestEnvelope,
        result: SearchExecutionResult,
    ) -> dict[str, Any]:
        data: dict[str, Any] = {
            "search_result": result.model_dump(mode="json")
        }
        serialized = json.dumps(data, ensure_ascii=False).encode("utf-8")
        if len(serialized) <= MAX_TOOL_RESULT_BYTES // 2:
            return data
        query_id = envelope.query_id or result.query_id
        if query_id:
            self._offloaded_search_results[query_id] = result.model_dump(
                mode="json"
            )
            return {"search_result_ref": query_id}
        return data

    def as_mapping(self) -> dict[ToolName, Callable[[RequestEnvelope, BaseModel], ToolResult]]:
        return {
            ToolName.FIND_BY_INGREDIENTS: self.find_by_ingredients,
            ToolName.FIND_BY_DISH: self.find_by_dish,
            ToolName.COMPARE_INGREDIENTS: self.compare_ingredients,
            ToolName.GET_ESSENTIAL_OPTIONAL: self.get_essential_optional,
            ToolName.GET_RECIPE: self.get_recipe,
            ToolName.SUGGEST_SUBSTITUTE: self.suggest_substitute,
            ToolName.FIND_RECIPE_WEB: self.find_recipe_web,
            ToolName.FIND_ARTICLES: self.find_articles,
            ToolName.FIND_VIDEOS: self.find_videos,
        }

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    def _load_preferences(
        self, envelope: RequestEnvelope
    ) -> PreferenceState | ToolResult:
        try:
            return self._preferences.get(envelope.account_id, envelope.conversation_id)
        except ConversationNotFoundError:
            return _tool_result(
                ToolName.FIND_BY_INGREDIENTS,
                envelope,
                ToolStatus.UNAUTHORIZED,
                reason="CONVERSATION_NOT_FOUND",
            )
        except Exception:
            return _tool_result(
                ToolName.FIND_BY_INGREDIENTS,
                envelope,
                ToolStatus.UNAVAILABLE,
                reason="PREFERENCE_READ_FAILURE",
            )

    @staticmethod
    def _revision(
        envelope: RequestEnvelope,
        *,
        preference_revision: int,
        snapshot_version: str | None = None,
        query_id: str | None = None,
        source_revision: str | None = None,
    ) -> RevisionRef:
        return RevisionRef(
            preference_revision=preference_revision,
            generation=envelope.generation,
            snapshot_version=snapshot_version,
            query_id=query_id or envelope.query_id,
            source_revision=source_revision,
        )

    # ------------------------------------------------------------------
    # search tools
    # ------------------------------------------------------------------
    def find_by_ingredients(
        self, envelope: RequestEnvelope, arguments: BaseModel
    ) -> ToolResult:
        args = FindByIngredientsArgs.model_validate(arguments.model_dump())
        prefs = self._load_preferences(envelope)
        if isinstance(prefs, ToolResult):
            return prefs.model_copy(update={"tool": ToolName.FIND_BY_INGREDIENTS})
        revision = self._revision(envelope, preference_revision=prefs.revision)

        cuisine_snapshot_version = args.cuisine_snapshot_version
        if args.cuisine_id is not None:
            try:
                options = list_eligible_cuisines(self._database_url)
            except Exception:
                return _tool_result(
                    ToolName.FIND_BY_INGREDIENTS,
                    envelope,
                    ToolStatus.UNAVAILABLE,
                    reason="CUISINE_OPTIONS_UNAVAILABLE",
                    revision_ref=revision,
                )
            if not options.available or options.snapshot_version is None:
                return _tool_result(
                    ToolName.FIND_BY_INGREDIENTS,
                    envelope,
                    ToolStatus.UNAVAILABLE,
                    reason="CUISINE_OPTIONS_UNAVAILABLE",
                    revision_ref=revision,
                )
            if (
                cuisine_snapshot_version is not None
                and cuisine_snapshot_version != options.snapshot_version
            ):
                return _tool_result(
                    ToolName.FIND_BY_INGREDIENTS,
                    envelope,
                    ToolStatus.STALE,
                    reason="STALE_CUISINE_OPTIONS",
                    revision_ref=revision.model_copy(
                        update={"snapshot_version": options.snapshot_version}
                    ),
                )
            check = validate_cuisine_selection(
                args.cuisine_id,
                args.cuisine_snapshot_version or options.snapshot_version,
                options,
            )
            if check.status.value in {"INVALID", "UNAVAILABLE", "STALE"}:
                status = {
                    "INVALID": ToolStatus.VALIDATION_ERROR,
                    "UNAVAILABLE": ToolStatus.UNAVAILABLE,
                    "STALE": ToolStatus.STALE,
                }[check.status.value]
                return _tool_result(
                    ToolName.FIND_BY_INGREDIENTS,
                    envelope,
                    status,
                    reason=f"CUISINE_{check.status.value}",
                    revision_ref=revision.model_copy(
                        update={"snapshot_version": check.snapshot_version}
                    ),
                )
            cuisine_snapshot_version = options.snapshot_version

        query = IngredientCatalogQuery(
            ingredient_names=_ingredient_names(args.ingredients_text),
            cuisine_id=args.cuisine_id,
            cuisine_snapshot_version=cuisine_snapshot_version,
            preferences=prefs.criteria(),
            preference_revision=prefs.revision,
            search_generation=str(envelope.generation),
        )
        try:
            catalog_response = self._catalog.query_ingredient_candidates(query)
        except Exception:
            return _tool_result(
                ToolName.FIND_BY_INGREDIENTS,
                envelope,
                ToolStatus.UNAVAILABLE,
                reason="CATALOG_QUERY_FAILURE",
                revision_ref=revision,
            )
        outcome = resolve_ingredient_search(catalog_response)
        revision = self._revision(
            envelope,
            preference_revision=prefs.revision,
            snapshot_version=catalog_response.snapshot_version,
        )
        recognized = tuple(
            item.canonical_name for item in catalog_response.recognized_ingredients
        )
        terminal = _ingredient_terminal(catalog_response, outcome.action)
        if terminal is not TerminalSearchStatus.SUCCESS:
            status = _terminal_to_tool_status(terminal)
            reason = _terminal_reason(terminal, outcome.action, catalog_response)
            return _tool_result(
                ToolName.FIND_BY_INGREDIENTS,
                envelope,
                status,
                reason=reason,
                revision_ref=revision,
            )

        query_id = envelope.query_id or f"query-{_short_id()}"
        result = SearchExecutionResult(
            status=SearchExecutionStatus.COMPLETED,
            terminal_status=TerminalSearchStatus.SUCCESS,
            path=SearchPath.INGREDIENTS,
            query_id=query_id,
            conversation_id=envelope.conversation_id,
            account_id=envelope.account_id,
            generation=envelope.generation,
            preference_revision=prefs.revision,
            snapshot_version=catalog_response.snapshot_version,
            action=outcome.action.value,
            ingredient_catalog_response=catalog_response,
            ingredient_outcome=outcome,
            recognized_ingredient_names=recognized,
        )
        revision = revision.model_copy(update={"query_id": query_id})
        return _tool_result(
            ToolName.FIND_BY_INGREDIENTS,
            envelope,
            ToolStatus.SUCCESS,
            data=self._search_result_data(envelope, result),
            revision_ref=revision,
        )

    def find_by_dish(self, envelope: RequestEnvelope, arguments: BaseModel) -> ToolResult:
        args = FindByDishArgs.model_validate(arguments.model_dump())
        prefs = self._load_preferences(envelope)
        if isinstance(prefs, ToolResult):
            return prefs.model_copy(update={"tool": ToolName.FIND_BY_DISH})
        revision = self._revision(envelope, preference_revision=prefs.revision)
        try:
            response = self._dish_searcher(
                self._database_url,
                args.recipe_name,
                preferences=prefs.criteria(),
            )
        except Exception:
            return _tool_result(
                ToolName.FIND_BY_DISH,
                envelope,
                ToolStatus.UNAVAILABLE,
                reason="DISH_SEARCH_FAILURE",
                revision_ref=revision,
            )
        revision = revision.model_copy(
            update={"snapshot_version": response.snapshot_version}
        )
        if response.status is DishSearchStatus.SUCCESS:
            query_id = envelope.query_id or f"query-{_short_id()}"
            result = SearchExecutionResult(
                status=SearchExecutionStatus.COMPLETED,
                terminal_status=TerminalSearchStatus.SUCCESS,
                path=SearchPath.RECIPE_NAME,
                query_id=query_id,
                conversation_id=envelope.conversation_id,
                account_id=envelope.account_id,
                generation=envelope.generation,
                preference_revision=prefs.revision,
                snapshot_version=response.snapshot_version,
                action="SHOW_RESULTS",
                dish_response=response,
            )
            revision = revision.model_copy(update={"query_id": query_id})
            return _tool_result(
                ToolName.FIND_BY_DISH,
                envelope,
                ToolStatus.SUCCESS,
                data=self._search_result_data(envelope, result),
                revision_ref=revision,
            )
        if response.status is DishSearchStatus.PREFERENCE_NO_MATCH:
            if envelope.query_id:
                self._relaxation_hints[envelope.query_id] = {
                    "lowest_verified_relaxation_calories": (
                        response.lowest_verified_relaxation_calories
                    ),
                }
            return _tool_result(
                ToolName.FIND_BY_DISH,
                envelope,
                ToolStatus.NO_MATCH,
                reason="PREFERENCE_NO_MATCH",
                revision_ref=revision,
            )
        if response.status is DishSearchStatus.NO_PLAUSIBLE_LOCAL_MATCH:
            return _tool_result(
                ToolName.FIND_BY_DISH,
                envelope,
                ToolStatus.NO_MATCH,
                reason="GENUINE_LOCAL_MISS",
                revision_ref=revision,
            )
        if response.status is DishSearchStatus.VALIDATION_ERROR:
            return _tool_result(
                ToolName.FIND_BY_DISH,
                envelope,
                ToolStatus.VALIDATION_ERROR,
                reason="INVALID_DISH_NAME",
                revision_ref=revision,
            )
        return _tool_result(
            ToolName.FIND_BY_DISH,
            envelope,
            ToolStatus.UNAVAILABLE,
            reason="CATALOGUE_UNAVAILABLE",
            revision_ref=revision,
        )

    def find_recipe_web(
        self, envelope: RequestEnvelope, arguments: BaseModel
    ) -> ToolResult:
        args = FindRecipeWebArgs.model_validate(arguments.model_dump())
        prefs = self._load_preferences(envelope)
        if isinstance(prefs, ToolResult):
            return prefs.model_copy(update={"tool": ToolName.FIND_RECIPE_WEB})
        revision = self._revision(envelope, preference_revision=prefs.revision)
        if self._web_fallback is None:
            return _tool_result(
                ToolName.FIND_RECIPE_WEB,
                envelope,
                ToolStatus.UNAVAILABLE,
                reason="WEB_FALLBACK_UNAVAILABLE",
                revision_ref=revision,
            )
        if self._web_admission is None or not self._web_admission(
            envelope.account_id, envelope.conversation_id
        ):
            return _tool_result(
                ToolName.FIND_RECIPE_WEB,
                envelope,
                ToolStatus.UNAVAILABLE,
                reason="WEB_ADMISSION_DENIED",
                revision_ref=revision,
            )
        try:
            raw_candidates = tuple(
                self._web_fallback.search_web_recipes(args.recipe_name)
            )
        except Exception:
            return _tool_result(
                ToolName.FIND_RECIPE_WEB,
                envelope,
                ToolStatus.PROVIDER_FAILURE,
                reason="WEB_PROVIDER_FAILURE",
                revision_ref=revision,
            )
        if not raw_candidates:
            return _tool_result(
                ToolName.FIND_RECIPE_WEB,
                envelope,
                ToolStatus.NO_MATCH,
                reason="WEB_NO_RESULTS",
                revision_ref=revision,
            )

        criteria = prefs.criteria()
        strict_preferences_active = (
            criteria.diet.value != "any"
            or criteria.max_calories_per_serving is not None
        )
        web_results: list[dict[str, Any]] = []
        rejected = 0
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
            unverified = strict_preferences_active or not passes_strict
            candidate = WebCandidateResult(
                recipe=recipe,
                cache_key=outcome.cache_key,
                transient_ref=outcome.transient_ref,
                unverified=unverified,
                preference_failure_reason=(
                    "Web nutrition/diet data is unverified and cannot meet "
                    "active strict filters."
                    if unverified
                    else None
                ),
            )
            web_results.append(candidate.model_dump(mode="json"))
        if not web_results:
            return _tool_result(
                ToolName.FIND_RECIPE_WEB,
                envelope,
                ToolStatus.VALIDATION_ERROR,
                reason="WEB_INVALID_EXTRACTION",
                revision_ref=revision,
            )
        return _tool_result(
            ToolName.FIND_RECIPE_WEB,
            envelope,
            ToolStatus.SUCCESS,
            data={"web_candidates": web_results},
            revision_ref=revision,
        )

    # ------------------------------------------------------------------
    # detail / comparison / substitution tools
    # ------------------------------------------------------------------
    def _detail_error(
        self,
        tool: ToolName,
        envelope: RequestEnvelope,
        exc: Exception,
        *,
        revision: RevisionRef | None = None,
    ) -> ToolResult:
        if isinstance(exc, ConversationNotFoundError):
            status, reason = ToolStatus.UNAUTHORIZED, "CONVERSATION_NOT_FOUND"
        elif isinstance(exc, SelectionNotFoundError):
            status, reason = ToolStatus.UNAUTHORIZED, "SELECTION_NOT_FOUND"
        elif isinstance(exc, SelectionExpiredError):
            status, reason = ToolStatus.STALE, "SELECTION_STALE"
        elif isinstance(exc, DetailValidationError):
            status, reason = ToolStatus.VALIDATION_ERROR, "DETAIL_INVALID"
        elif isinstance(exc, DetailUnavailableError):
            status, reason = ToolStatus.UNAVAILABLE, "DETAIL_UNAVAILABLE"
        elif isinstance(exc, (DetailStorageError, RecipeDataError)):
            status, reason = ToolStatus.UNAVAILABLE, "DETAIL_STORAGE_FAILURE"
        else:
            status, reason = ToolStatus.UNAVAILABLE, "DETAIL_FAILURE"
        return _tool_result(
            tool,
            envelope,
            status,
            reason=reason,
            revision_ref=revision
            or RevisionRef(
                preference_revision=envelope.preference_revision,
                generation=envelope.generation,
                query_id=envelope.query_id,
            ),
        )

    def get_recipe(self, envelope: RequestEnvelope, arguments: BaseModel) -> ToolResult:
        args = GetRecipeArgs.model_validate(arguments.model_dump())
        prefs = self._load_preferences(envelope)
        if isinstance(prefs, ToolResult):
            return prefs.model_copy(update={"tool": ToolName.GET_RECIPE})
        revision = self._revision(
            envelope, preference_revision=prefs.revision
        )
        try:
            view = self._details.open_detail(
                envelope.account_id, envelope.conversation_id, args.handle_id
            )
        except Exception as exc:
            return self._detail_error(
                ToolName.GET_RECIPE, envelope, exc, revision=revision
            )
        revision = revision.model_copy(update={"snapshot_version": view.snapshot_version})
        return _tool_result(
            ToolName.GET_RECIPE,
            envelope,
            ToolStatus.SUCCESS,
            data={"detail": view.model_dump(mode="json")},
            revision_ref=revision,
        )

    def get_essential_optional(
        self, envelope: RequestEnvelope, arguments: BaseModel
    ) -> ToolResult:
        args = GetEssentialOptionalArgs.model_validate(arguments.model_dump())
        prefs = self._load_preferences(envelope)
        if isinstance(prefs, ToolResult):
            return prefs.model_copy(
                update={"tool": ToolName.GET_ESSENTIAL_OPTIONAL}
            )
        revision = self._revision(envelope, preference_revision=prefs.revision)
        try:
            source, ref, _handle_row = self._handles.resolve(
                envelope.account_id, envelope.conversation_id, args.handle_id
            )
        except Exception as exc:
            return self._detail_error(
                ToolName.GET_ESSENTIAL_OPTIONAL, envelope, exc, revision=revision
            )
        if source != "local":
            return _tool_result(
                ToolName.GET_ESSENTIAL_OPTIONAL,
                envelope,
                ToolStatus.NO_MATCH,
                reason="WEB_LABELS_UNAVAILABLE",
                revision_ref=revision,
            )
        snapshot_version = str(ref.get("snapshot_version") or "")
        source_srno = str(ref.get("source_srno") or "")
        if not snapshot_version or not source_srno:
            return _tool_result(
                ToolName.GET_ESSENTIAL_OPTIONAL,
                envelope,
                ToolStatus.VALIDATION_ERROR,
                reason="SELECTION_REFERENCE_INVALID",
                revision_ref=revision,
            )
        try:
            labels = load_recipe_roles(
                self._database_url, snapshot_version, source_srno
            )
        except RecipeDataError:
            return _tool_result(
                ToolName.GET_ESSENTIAL_OPTIONAL,
                envelope,
                ToolStatus.UNAVAILABLE,
                reason="ROLE_STORAGE_FAILURE",
                revision_ref=revision.model_copy(
                    update={"snapshot_version": snapshot_version}
                ),
            )
        if not labels:
            return _tool_result(
                ToolName.GET_ESSENTIAL_OPTIONAL,
                envelope,
                ToolStatus.NO_MATCH,
                reason="NO_SAVED_ROLES",
                revision_ref=revision.model_copy(
                    update={"snapshot_version": snapshot_version}
                ),
            )
        return _tool_result(
            ToolName.GET_ESSENTIAL_OPTIONAL,
            envelope,
            ToolStatus.SUCCESS,
            data={
                "snapshot_version": snapshot_version,
                "source_srno": source_srno,
                "generated_at_request_time": False,
                "labels": [label.model_dump(mode="json") for label in labels],
            },
            revision_ref=revision.model_copy(
                update={"snapshot_version": snapshot_version}
            ),
        )

    def compare_ingredients(
        self, envelope: RequestEnvelope, arguments: BaseModel
    ) -> ToolResult:
        args = CompareIngredientsArgs.model_validate(arguments.model_dump())
        prefs = self._load_preferences(envelope)
        if isinstance(prefs, ToolResult):
            return prefs.model_copy(update={"tool": ToolName.COMPARE_INGREDIENTS})
        revision = self._revision(envelope, preference_revision=prefs.revision)
        try:
            view = self._details.open_detail(
                envelope.account_id, envelope.conversation_id, args.handle_id
            )
        except Exception as exc:
            return self._detail_error(
                ToolName.COMPARE_INGREDIENTS, envelope, exc, revision=revision
            )
        return _tool_result(
            ToolName.COMPARE_INGREDIENTS,
            envelope,
            ToolStatus.SUCCESS,
            data={"comparison": view.comparison.model_dump(mode="json")},
            revision_ref=revision.model_copy(
                update={"snapshot_version": view.snapshot_version}
            ),
        )

    def suggest_substitute(
        self, envelope: RequestEnvelope, arguments: BaseModel
    ) -> ToolResult:
        args = SuggestSubstituteArgs.model_validate(arguments.model_dump())
        prefs = self._load_preferences(envelope)
        if isinstance(prefs, ToolResult):
            return prefs.model_copy(update={"tool": ToolName.SUGGEST_SUBSTITUTE})
        revision = self._revision(envelope, preference_revision=prefs.revision)
        try:
            suggestions = self._details.suggest_substitute(
                envelope.account_id,
                envelope.conversation_id,
                args.handle_id,
                args.ingredient,
            )
        except Exception as exc:
            return self._detail_error(
                ToolName.SUGGEST_SUBSTITUTE, envelope, exc, revision=revision
            )
        if not suggestions:
            return _tool_result(
                ToolName.SUGGEST_SUBSTITUTE,
                envelope,
                ToolStatus.NO_MATCH,
                reason="NO_SUBSTITUTION_AVAILABLE",
                revision_ref=revision,
            )
        return _tool_result(
            ToolName.SUGGEST_SUBSTITUTE,
            envelope,
            ToolStatus.SUCCESS,
            data={
                "ingredient": suggestions[0].ingredient,
                "suggestions": [
                    suggestion.model_dump(mode="json") for suggestion in suggestions
                ],
            },
            revision_ref=revision,
        )

    # ------------------------------------------------------------------
    # related content tools
    # ------------------------------------------------------------------
    def find_articles(self, envelope: RequestEnvelope, arguments: BaseModel) -> ToolResult:
        args = FindArticlesArgs.model_validate(arguments.model_dump())
        return self._related(
            envelope,
            ToolName.FIND_ARTICLES,
            "article",
            "find_articles",
            args.recipe_name,
        )

    def find_videos(self, envelope: RequestEnvelope, arguments: BaseModel) -> ToolResult:
        args = FindVideosArgs.model_validate(arguments.model_dump())
        return self._related(
            envelope,
            ToolName.FIND_VIDEOS,
            "video",
            "find_videos",
            args.recipe_name,
        )

    def _related(
        self,
        envelope: RequestEnvelope,
        tool: ToolName,
        kind: str,
        method_name: str,
        recipe_name: str,
    ) -> ToolResult:
        prefs = self._load_preferences(envelope)
        if isinstance(prefs, ToolResult):
            return prefs.model_copy(update={"tool": tool})
        revision = self._revision(envelope, preference_revision=prefs.revision)
        if self._related_tools is None:
            return _tool_result(
                tool,
                envelope,
                ToolStatus.UNAVAILABLE,
                reason="RELATED_TOOLS_UNAVAILABLE",
                revision_ref=revision,
            )
        method = getattr(self._related_tools, method_name, None)
        if not callable(method):
            return _tool_result(
                tool,
                envelope,
                ToolStatus.UNAVAILABLE,
                reason="RELATED_TOOL_NOT_IMPLEMENTED",
                revision_ref=revision,
            )
        try:
            raw_items = method(recipe_name)
        except Exception:
            return _tool_result(
                tool,
                envelope,
                ToolStatus.PROVIDER_FAILURE,
                reason="RELATED_PROVIDER_FAILURE",
                revision_ref=revision,
            )
        links: list[dict[str, str]] = []
        seen: set[str] = set()
        for item in raw_items or ():
            if isinstance(item, Mapping):
                title = item.get("title")
                url = item.get("url")
            else:
                title = getattr(item, "title", None)
                url = getattr(item, "url", None)
            if not isinstance(title, str) or not isinstance(url, str):
                continue
            clean_title = sanitize_untrusted_text(title, max_len=200)
            clean_url = url.strip()
            if not clean_title or not clean_url:
                continue
            if len(clean_url) > MAX_RELATED_URL_LENGTH:
                continue
            try:
                validated_url = validate_external_https_url(
                    clean_url, dns_resolver=self._dns_resolver
                )
            except RecipeDataError:
                continue
            if validated_url in seen:
                continue
            seen.add(validated_url)
            links.append(
                {"title": clean_title, "url": validated_url, "kind": kind}
            )
            if len(links) >= MAX_RELATED_LINKS_PER_TYPE:
                break
        if not links:
            return _tool_result(
                tool,
                envelope,
                ToolStatus.NO_MATCH,
                reason="NO_RELATED_CONTENT",
                revision_ref=revision,
            )
        return _tool_result(
            tool,
            envelope,
            ToolStatus.SUCCESS,
            data={"links": links},
            revision_ref=revision,
        )


def _ingredient_names(text: str) -> tuple[str, ...]:
    from ..search_start.contracts import parse_ingredient_text

    return parse_ingredient_text(text)


def _short_id() -> str:
    import uuid

    return uuid.uuid4().hex[:20]


def _terminal_to_tool_status(terminal: TerminalSearchStatus) -> ToolStatus:
    if terminal is TerminalSearchStatus.SUCCESS:
        return ToolStatus.SUCCESS
    if terminal in {
        TerminalSearchStatus.NO_MATCH,
        TerminalSearchStatus.PREFERENCE_NO_MATCH,
    }:
        return ToolStatus.NO_MATCH
    if terminal is TerminalSearchStatus.STALE:
        return ToolStatus.STALE
    if terminal is TerminalSearchStatus.VALIDATION_ERROR:
        return ToolStatus.VALIDATION_ERROR
    if terminal is TerminalSearchStatus.FAILED:
        return ToolStatus.UNAVAILABLE
    return ToolStatus.UNAVAILABLE


def _terminal_reason(
    terminal: TerminalSearchStatus,
    action: IngredientSearchAction,
    response: CatalogResponse,
) -> str:
    if terminal is TerminalSearchStatus.VALIDATION_ERROR:
        return "INVALID_INGREDIENTS"
    if terminal is TerminalSearchStatus.PREFERENCE_NO_MATCH:
        return "PREFERENCE_NO_MATCH"
    if terminal is TerminalSearchStatus.STALE:
        return "STALE_CATALOGUE"
    if terminal is TerminalSearchStatus.NO_MATCH:
        if action is IngredientSearchAction.OFFER_CUISINE_BROADENING:
            return "CUISINE_NO_MATCH"
        return "NO_MATCH"
    if response.status is CatalogStatus.UNAVAILABLE:
        return "CATALOGUE_UNAVAILABLE"
    return "CATALOGUE_UNAVAILABLE"


def _ingredient_terminal(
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
    if action is IngredientSearchAction.CORRECT_INGREDIENTS:
        return TerminalSearchStatus.VALIDATION_ERROR
    if action in {
        IngredientSearchAction.SHOW_NO_MATCH,
        IngredientSearchAction.SHOW_OTHER_POSSIBILITIES,
        IngredientSearchAction.OFFER_CUISINE_BROADENING,
    }:
        return TerminalSearchStatus.NO_MATCH
    if action is IngredientSearchAction.SHOW_RESULTS:
        return TerminalSearchStatus.SUCCESS
    if response.status is CatalogStatus.NO_MATCH:
        return TerminalSearchStatus.NO_MATCH
    return TerminalSearchStatus.UNAVAILABLE


__all__ = [
    "AgentToolAdapters",
    "MAX_RELATED_LINKS_PER_TYPE",
    "MAX_RELATED_URL_LENGTH",
    "WebRecipeSearchPort",
]

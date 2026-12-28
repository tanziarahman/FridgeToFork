"""Feature 10 orchestration: typed/free-form turns, deterministic chains, and rendering."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any, Callable, Mapping, Sequence

from pydantic import ValidationError

from ..conversations.service import (
    ConversationNotFoundError,
    ConversationService,
    ConversationValidationError,
    MessageRole,
)
from ..ingredient_search.contracts import DietPreference, PreferenceCriteria
from ..preferences.service import (
    PreferenceError,
    PreferenceRevisionConflict,
    PreferenceService,
    PreferenceState,
    PreferenceUpdate,
    PreferenceValidationError,
)
from ..recipe_data.web_recipes import (
    RawWebRecipeCandidate,
    TransientWebRecipeStore,
    WebRecipeDisposition,
)
from ..recipes.service import (
    DetailStorageError,
    DetailUnavailableError,
    DetailValidationError,
    RecipeDetailView,
    SelectionExpiredError,
    SelectionNotFoundError,
)
from ..search_results.contracts import ResultCard
from ..search_start.contracts import (
    IngredientSearchStartRequest,
    RecipeNameSearchStartRequest,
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
    SearchValidationError,
    TerminalSearchStatus,
    WebCandidateResult,
    parse_typed_search_request,
)
from ..search_start.service import SearchApplication
from .adapters import AgentToolAdapters, WebRecipeSearchPort
from .contracts import (
    AgentReply,
    FindByIngredientsArgs,
    GetEssentialOptionalArgs,
    GetRecipeArgs,
    IntentKind,
    MAX_TOOL_RESULT_BYTES,
    ReplyStatus,
    RequestEnvelope,
    RevisionRef,
    SuggestSubstituteArgs,
    ToolCall,
    ToolName,
    ToolResult,
    ToolStatus,
)
from .model import (
    ModelAdapter,
    FakeLLM,
    decision_to_request,
    deterministic_summary,
    failure_summary,
    parse_intent_proposal,
    render_links,
    sanitize_explanation,
)
from .registry import ToolRegistry


class AgentService:
    """Executes deterministic Feature 10 chains behind the single tool registry.

    Feature 1 owns conversation/auth/envelope state; this service uses
    ``SearchApplication`` for turn persistence/idempotency and delegates every
    data operation to the owning feature adapter. The model is consulted only
    for free-form intent parsing and free-form explanation phrasing.
    """

    def __init__(
        self,
        database_url: str,
        *,
        model: ModelAdapter | None = None,
        adapters: AgentToolAdapters | None = None,
        registry: ToolRegistry | None = None,
        tools: Mapping[ToolName | str, Any] | None = None,
        authorize: Callable[[str, str], bool] | None = None,
        catalog: Any | None = None,
        dish_searcher: Callable[..., Any] | None = None,
        web_fallback: WebRecipeSearchPort | None = None,
        web_admission: Callable[[str, str], bool] | None = None,
        transient_store: TransientWebRecipeStore | None = None,
        related_tools: Any | None = None,
        dns_resolver: Callable[[str], Sequence[str]] | None = None,
        clock: Callable[[], datetime] | None = None,
        persist_messages: bool = True,
    ) -> None:
        self._database_url = database_url
        self._clock = clock or (lambda: datetime.now(UTC))
        self._persist_messages = persist_messages
        self._conversations = ConversationService(database_url, clock=self._clock)
        self._preferences = PreferenceService(database_url, clock=self._clock)
        self._transient_store = transient_store or TransientWebRecipeStore()
        self._adapters = adapters or AgentToolAdapters(
            database_url,
            web_fallback=web_fallback,
            web_admission=web_admission,
            transient_store=self._transient_store,
            related_tools=related_tools,
            dns_resolver=dns_resolver,
            catalog=catalog,
            dish_searcher=dish_searcher,
            clock=self._clock,
        )
        self._model = model or FakeLLM()
        if registry is not None:
            self._registry = registry
        else:
            implementations = (
                tools if tools is not None else self._adapters.as_mapping()
            )
            self._registry = ToolRegistry(
                implementations,
                authorize=authorize or self._authorize_conversation,
            )
        self._search = SearchApplication(
            database_url,
            catalog=catalog,
            dish_searcher=dish_searcher,
            web_fallback=None,
            transient_store=self._transient_store,
            web_admission=web_admission,
            dns_resolver=dns_resolver,
            clock=self._clock,
            dispatch_override=self._dispatch_search,
        )
        self._last_tool_results: dict[str, tuple[ToolResult, ...]] = {}
        self._last_turn_results: dict[tuple[str, str, str], tuple[ToolResult, ...]] = {}

    # ------------------------------------------------------------------
    # properties
    # ------------------------------------------------------------------
    @property
    def registry(self) -> ToolRegistry:
        return self._registry

    @property
    def adapters(self) -> AgentToolAdapters:
        return self._adapters

    @property
    def search(self) -> SearchApplication:
        return self._search

    @property
    def model(self) -> ModelAdapter:
        return self._model

    @property
    def transient_store(self) -> TransientWebRecipeStore:
        return self._transient_store

    # ------------------------------------------------------------------
    # public turn API
    # ------------------------------------------------------------------
    def submit_typed(
        self,
        account_id: str,
        conversation_id: str,
        request: SearchStartRequest,
        *,
        idempotency_key: str,
        correlation_id: str | None = None,
        expected_preference_revision: int | None = None,
    ) -> AgentReply:
        return self._submit_request(
            account_id=account_id,
            conversation_id=conversation_id,
            request=request,
            idempotency_key=idempotency_key,
            correlation_id=correlation_id,
            expected_preference_revision=expected_preference_revision,
            intent_source="typed",
            use_model_phrasing=False,
            free_form_context=None,
            user_message_content=None,
        )

    def submit_free_form(
        self,
        account_id: str,
        conversation_id: str,
        user_text: str,
        *,
        idempotency_key: str,
        correlation_id: str | None = None,
        expected_preference_revision: int | None = None,
    ) -> AgentReply:
        key = (idempotency_key or "").strip()
        if not key or len(key) > 128:
            return AgentReply(
                status=ReplyStatus.VALIDATION_ERROR,
                intent_source="free_form",
                reason="INVALID_IDEMPOTENCY_KEY",
                message="A valid idempotency key is required.",
            )
        if not isinstance(user_text, str) or not user_text.strip():
            return AgentReply(
                status=ReplyStatus.VALIDATION_ERROR,
                intent_source="free_form",
                reason="EMPTY_REQUEST",
                message="Enter a request before searching.",
            )
        text = user_text.strip()
        if len(text) > 4000:
            return AgentReply(
                status=ReplyStatus.VALIDATION_ERROR,
                intent_source="free_form",
                reason="REQUEST_TOO_LONG",
                message="The request is too long.",
            )
        try:
            conversation = self._conversations.get(account_id, conversation_id)
        except ConversationNotFoundError:
            return AgentReply(
                status=ReplyStatus.UNAUTHORIZED,
                intent_source="free_form",
                reason="CONVERSATION_NOT_FOUND",
                message=failure_summary(ToolStatus.UNAUTHORIZED),
            )
        except Exception:
            return AgentReply(
                status=ReplyStatus.UNAVAILABLE,
                intent_source="free_form",
                reason="CONVERSATION_READ_FAILURE",
                message=failure_summary(ToolStatus.UNAVAILABLE),
            )

        try:
            messages = self._conversations.build_context(
                account_id, conversation_id
            )
            context = tuple(
                {"role": message.role.value, "content": message.content}
                for message in messages
            )
        except Exception:
            return AgentReply(
                status=ReplyStatus.UNAVAILABLE,
                intent_source="free_form",
                reason="CONTEXT_READ_FAILURE",
                message=failure_summary(ToolStatus.UNAVAILABLE),
            )

        try:
            raw_decision = self._model.interpret_intent(
                context=context, user_text=text
            )
        except Exception:
            return AgentReply(
                status=ReplyStatus.PROVIDER_FAILURE,
                intent_source="free_form",
                reason="MODEL_PROVIDER_FAILURE",
                message=failure_summary(ToolStatus.PROVIDER_FAILURE),
                preference_revision=conversation.preference_revision,
            )
        decision = parse_intent_proposal(raw_decision)
        if decision.kind is IntentKind.CLARIFICATION:
            clarification = (
                decision.clarification_question
                or "Could you clarify what you would like to cook?"
            )
            reply = AgentReply(
                status=ReplyStatus.CLARIFICATION,
                intent_source="free_form",
                reason="CLARIFICATION_REQUIRED",
                message=clarification,
                clarification_question=clarification,
                explanation=clarification,
                preference_revision=conversation.preference_revision,
            )
            self._persist_chat_turn(
                account_id,
                conversation_id,
                key,
                user_text=text,
                assistant_text=clarification,
                metadata={"reply_status": reply.status.value},
            )
            return reply
        if decision.kind is IntentKind.VALIDATION_ERROR:
            reply = AgentReply(
                status=ReplyStatus.VALIDATION_ERROR,
                intent_source="free_form",
                reason="INVALID_INTENT",
                message=decision.message
                or "The request could not be validated. Please use a search form.",
                preference_revision=conversation.preference_revision,
            )
            self._persist_chat_turn(
                account_id,
                conversation_id,
                key,
                user_text=text,
                assistant_text=reply.message,
                metadata={"reply_status": reply.status.value},
            )
            return reply
        try:
            request = decision_to_request(decision)
        except Exception:
            return AgentReply(
                status=ReplyStatus.VALIDATION_ERROR,
                intent_source="free_form",
                reason="INVALID_INTENT",
                message="The request could not be validated. Please use a search form.",
                preference_revision=conversation.preference_revision,
            )
        return self._submit_request(
            account_id=account_id,
            conversation_id=conversation_id,
            request=request,
            idempotency_key=key,
            correlation_id=correlation_id,
            expected_preference_revision=expected_preference_revision,
            intent_source="free_form",
            use_model_phrasing=True,
            free_form_context=context,
            user_message_content=text,
        )

    def open_recipe(
        self,
        account_id: str,
        conversation_id: str,
        *,
        query_id: str,
        candidate_id: str,
        idempotency_key: str,
        correlation_id: str | None = None,
        substitute_ingredient: str | None = None,
        include_related: bool = True,
    ) -> AgentReply:
        key = (idempotency_key or "").strip()
        if not key or len(key) > 128:
            return AgentReply(
                status=ReplyStatus.VALIDATION_ERROR,
                reason="INVALID_IDEMPOTENCY_KEY",
                message="A valid idempotency key is required.",
            )
        try:
            prefs = self._preferences.get(account_id, conversation_id)
            conversation = self._conversations.get(account_id, conversation_id)
        except ConversationNotFoundError:
            return AgentReply(
                status=ReplyStatus.UNAUTHORIZED,
                reason="CONVERSATION_NOT_FOUND",
                message=failure_summary(ToolStatus.UNAUTHORIZED),
            )
        except Exception:
            return AgentReply(
                status=ReplyStatus.UNAVAILABLE,
                reason="PREFERENCE_READ_FAILURE",
                message=failure_summary(ToolStatus.UNAVAILABLE),
            )
        try:
            handle = self._adapters.selection_handles.create_handle(
                account_id,
                conversation_id,
                query_id=query_id,
                candidate_id=candidate_id,
            )
        except SelectionExpiredError:
            return AgentReply(
                status=ReplyStatus.STALE,
                reason="SELECTION_STALE",
                message="These results are stale; rerun the search before selecting.",
                preference_revision=prefs.revision,
            )
        except SelectionNotFoundError:
            return AgentReply(
                status=ReplyStatus.UNAUTHORIZED,
                reason="SELECTION_NOT_FOUND",
                message=failure_summary(ToolStatus.UNAUTHORIZED),
                preference_revision=prefs.revision,
            )
        except DetailStorageError:
            return AgentReply(
                status=ReplyStatus.UNAVAILABLE,
                reason="SELECTION_STORAGE_FAILURE",
                message=failure_summary(ToolStatus.UNAVAILABLE),
                preference_revision=prefs.revision,
            )
        envelope = RequestEnvelope(
            account_id=account_id,
            conversation_id=conversation_id,
            idempotency_key=key,
            correlation_id=correlation_id or f"corr-{uuid.uuid4().hex[:16]}",
            generation=conversation.active_generation,
            preference_revision=prefs.revision,
            query_id=query_id,
        )
        tool_results: list[ToolResult] = []
        detail_result = self._registry.dispatch(
            envelope,
            ToolName.GET_RECIPE,
            {"handle_id": handle.handle_id},
        )
        tool_results.append(detail_result)
        detail: RecipeDetailView | None = None
        if detail_result.status is ToolStatus.SUCCESS:
            raw_detail = (
                detail_result.data.get("detail")
                if isinstance(detail_result.data, Mapping)
                else None
            )
            if isinstance(raw_detail, Mapping):
                try:
                    detail = RecipeDetailView.model_validate(raw_detail)
                except ValidationError:
                    detail = None
            if detail is None:
                detail_result = ToolResult(
                    tool=ToolName.GET_RECIPE,
                    status=ToolStatus.UNAVAILABLE,
                    reason="DETAIL_PAYLOAD_INVALID",
                    revision_ref=detail_result.revision_ref,
                )
                tool_results[0] = detail_result

        facts: dict[str, Any] = {}
        if detail_result.status is ToolStatus.SUCCESS:
            labels_result = self._registry.dispatch(
                envelope,
                ToolName.GET_ESSENTIAL_OPTIONAL,
                {"handle_id": handle.handle_id},
            )
            tool_results.append(labels_result)
            compare_result = self._registry.dispatch(
                envelope,
                ToolName.COMPARE_INGREDIENTS,
                {"handle_id": handle.handle_id},
            )
            tool_results.append(compare_result)
            if labels_result.status is ToolStatus.SUCCESS and labels_result.data:
                facts["labels"] = labels_result.data.get("labels", [])
            if compare_result.status is ToolStatus.SUCCESS and compare_result.data:
                facts["comparison"] = compare_result.data.get("comparison")
            if substitute_ingredient and substitute_ingredient.strip():
                sub_result = self._registry.dispatch(
                    envelope,
                    ToolName.SUGGEST_SUBSTITUTE,
                    {
                        "handle_id": handle.handle_id,
                        "ingredient": substitute_ingredient,
                    },
                )
                tool_results.append(sub_result)
                if sub_result.status is ToolStatus.SUCCESS and sub_result.data:
                    facts["substitutions"] = sub_result.data.get("suggestions", [])
            if include_related:
                for tool, method in (
                    (ToolName.FIND_ARTICLES, "find_articles"),
                    (ToolName.FIND_VIDEOS, "find_videos"),
                ):
                    related = self._registry.dispatch(
                        envelope,
                        tool,
                        {"recipe_name": detail.name if detail is not None else ""},
                    )
                    tool_results.append(related)

        results_tuple = tuple(tool_results)
        reply_status = self._reply_status_for_tool(detail_result)
        explanation = deterministic_summary((detail_result,))
        message = (
            explanation
            if reply_status is ReplyStatus.SUCCESS
            else failure_summary(detail_result.status)
        )
        links = render_links(results_tuple)
        if links:
            facts["links"] = list(links)
        reply = AgentReply(
            status=reply_status,
            intent_source="typed",
            path=detail_detail_path(detail),
            reason=detail_result.reason,
            query_id=query_id,
            generation=conversation.active_generation,
            preference_revision=prefs.revision,
            tool_results=results_tuple,
            detail=detail,
            links=links,
            facts=facts,
            explanation=explanation,
            message=message,
        )
        self._persist_turn_assistant(
            account_id,
            conversation_id,
            key,
            reply.visible_text,
            {
                "agent_turn": True,
                "kind": "detail",
                "query_id": query_id,
                "generation": conversation.active_generation,
                "preference_revision": prefs.revision,
                "reply_status": reply.status.value,
            },
        )
        return reply

    def suggest_substitute(
        self,
        account_id: str,
        conversation_id: str,
        *,
        handle_id: str,
        ingredient: str,
        idempotency_key: str,
        correlation_id: str | None = None,
    ) -> AgentReply:
        key = (idempotency_key or "").strip()
        if not key or len(key) > 128:
            return AgentReply(
                status=ReplyStatus.VALIDATION_ERROR,
                reason="INVALID_IDEMPOTENCY_KEY",
                message="A valid idempotency key is required.",
            )
        try:
            prefs = self._preferences.get(account_id, conversation_id)
            conversation = self._conversations.get(account_id, conversation_id)
        except ConversationNotFoundError:
            return AgentReply(
                status=ReplyStatus.UNAUTHORIZED,
                reason="CONVERSATION_NOT_FOUND",
                message=failure_summary(ToolStatus.UNAUTHORIZED),
            )
        except Exception:
            return AgentReply(
                status=ReplyStatus.UNAVAILABLE,
                reason="PREFERENCE_READ_FAILURE",
                message=failure_summary(ToolStatus.UNAVAILABLE),
            )
        envelope = RequestEnvelope(
            account_id=account_id,
            conversation_id=conversation_id,
            idempotency_key=key,
            correlation_id=correlation_id or f"corr-{uuid.uuid4().hex[:16]}",
            generation=conversation.active_generation,
            preference_revision=prefs.revision,
        )
        result = self._registry.dispatch(
            envelope,
            ToolName.SUGGEST_SUBSTITUTE,
            {"handle_id": handle_id, "ingredient": ingredient},
        )
        facts: dict[str, Any] = {}
        if result.status is ToolStatus.SUCCESS and result.data:
            facts["substitutions"] = result.data.get("suggestions", [])
            facts["ingredient"] = result.data.get("ingredient")
        reply = AgentReply(
            status=self._reply_status_for_tool(result),
            intent_source="typed",
            reason=result.reason,
            generation=conversation.active_generation,
            preference_revision=prefs.revision,
            tool_results=(result,),
            facts=facts,
            explanation=deterministic_summary((result,)),
            message=(
                deterministic_summary((result,))
                if result.status is ToolStatus.SUCCESS
                else failure_summary(result.status)
            ),
        )
        self._persist_turn_assistant(
            account_id,
            conversation_id,
            key,
            reply.visible_text,
            {
                "agent_turn": True,
                "kind": "substitute",
                "generation": conversation.active_generation,
                "preference_revision": prefs.revision,
                "reply_status": reply.status.value,
            },
        )
        return reply

    def update_preferences(
        self,
        account_id: str,
        conversation_id: str,
        expected_revision: int,
        update: PreferenceUpdate,
        *,
        idempotency_key: str | None = None,
    ) -> AgentReply:
        try:
            new_prefs = self._preferences.update(
                account_id, conversation_id, expected_revision, update
            )
        except ConversationNotFoundError:
            return AgentReply(
                status=ReplyStatus.UNAUTHORIZED,
                reason="CONVERSATION_NOT_FOUND",
                message=failure_summary(ToolStatus.UNAUTHORIZED),
            )
        except PreferenceRevisionConflict:
            return AgentReply(
                status=ReplyStatus.STALE,
                reason="STALE_PREFERENCE_REVISION",
                message="Preferences changed; reload before updating.",
            )
        except PreferenceValidationError as exc:
            return AgentReply(
                status=ReplyStatus.VALIDATION_ERROR,
                reason="INVALID_PREFERENCE_UPDATE",
                message=str(exc)[:160],
            )
        except PreferenceError:
            return AgentReply(
                status=ReplyStatus.UNAVAILABLE,
                reason="PREFERENCE_STORAGE_FAILURE",
                message=failure_summary(ToolStatus.UNAVAILABLE),
            )
        return self.rerun_active_search(
            account_id,
            conversation_id,
            expected_preference_revision=new_prefs.revision,
            idempotency_key=idempotency_key,
        )

    def rerun_active_search(
        self,
        account_id: str,
        conversation_id: str,
        *,
        expected_preference_revision: int,
        idempotency_key: str | None = None,
    ) -> AgentReply:
        """Re-run the active search at an already-persisted preference revision."""
        try:
            active = self._search.get_active_search(account_id, conversation_id)
        except SearchStartError:
            active = None
        if not active or not isinstance(active.get("request"), Mapping):
            return AgentReply(
                status=ReplyStatus.SUCCESS,
                intent_source="typed",
                preference_revision=expected_preference_revision,
                facts={"preference_revision": expected_preference_revision},
                explanation="Preferences saved.",
                message="Preferences saved.",
            )
        payload = dict(active["request"])
        selected_path = payload.pop("path", None)
        try:
            request = parse_typed_search_request(selected_path, payload)
        except SearchValidationError:
            return AgentReply(
                status=ReplyStatus.SUCCESS,
                intent_source="typed",
                preference_revision=expected_preference_revision,
                facts={"preference_revision": expected_preference_revision},
                explanation="Preferences saved.",
                message="Preferences saved.",
            )
        rerun_key = (
            (idempotency_key or "").strip()
            or f"pref-rerun-{expected_preference_revision}-{uuid.uuid4().hex[:16]}"
        )
        return self._submit_request(
            account_id=account_id,
            conversation_id=conversation_id,
            request=request,
            idempotency_key=rerun_key,
            correlation_id=None,
            expected_preference_revision=expected_preference_revision,
            intent_source="typed",
            use_model_phrasing=False,
            free_form_context=None,
            user_message_content=None,
        )

    # ------------------------------------------------------------------
    # internal request path
    # ------------------------------------------------------------------
    def _submit_request(
        self,
        *,
        account_id: str,
        conversation_id: str,
        request: SearchStartRequest,
        idempotency_key: str,
        correlation_id: str | None,
        expected_preference_revision: int | None,
        intent_source: str,
        use_model_phrasing: bool,
        free_form_context: tuple[dict[str, str], ...] | None,
        user_message_content: str | None,
    ) -> AgentReply:
        key = (idempotency_key or "").strip()
        if not key or len(key) > 128:
            return AgentReply(
                status=ReplyStatus.VALIDATION_ERROR,
                intent_source=intent_source,
                reason="INVALID_IDEMPOTENCY_KEY",
                message="A valid idempotency key is required.",
            )
        try:
            result = self._search.submit(
                account_id,
                conversation_id,
                request,
                idempotency_key=key,
                expected_preference_revision=expected_preference_revision,
                persist_assistant_summary=False,
                user_message_content=user_message_content,
            )
        except ConversationNotFoundError:
            return AgentReply(
                status=ReplyStatus.UNAUTHORIZED,
                intent_source=intent_source,
                path=request.path,
                reason="CONVERSATION_NOT_FOUND",
                message=failure_summary(ToolStatus.UNAUTHORIZED),
            )
        except PreferenceRevisionConflict:
            return AgentReply(
                status=ReplyStatus.STALE,
                intent_source=intent_source,
                path=request.path,
                reason="STALE_PREFERENCE_REVISION",
                message="Preferences changed; reload before searching.",
            )
        except SearchIdempotencyConflict:
            return AgentReply(
                status=ReplyStatus.VALIDATION_ERROR,
                intent_source=intent_source,
                path=request.path,
                reason="IDEMPOTENCY_CONFLICT",
                message="That request key was already used for another search.",
            )
        except (SearchValidationError, ConversationValidationError) as exc:
            return AgentReply(
                status=ReplyStatus.VALIDATION_ERROR,
                intent_source=intent_source,
                path=request.path,
                reason="VALIDATION_ERROR",
                message=str(exc)[:240],
            )
        except (SearchDispatchError, SearchStartError):
            return AgentReply(
                status=ReplyStatus.UNAVAILABLE,
                intent_source=intent_source,
                path=request.path,
                reason="SEARCH_STORAGE_FAILURE",
                message=failure_summary(ToolStatus.UNAVAILABLE),
            )
        except Exception:
            return AgentReply(
                status=ReplyStatus.UNAVAILABLE,
                intent_source=intent_source,
                path=request.path,
                reason="SEARCH_UNAVAILABLE",
                message=failure_summary(ToolStatus.UNAVAILABLE),
            )

        tool_results = self._last_turn_results.pop(
            (account_id, conversation_id, key), ()
        )
        if result.query_id:
            tool_results = tool_results or self._last_tool_results.pop(
                result.query_id, ()
            )

        is_current = (
            result.status is not SearchExecutionStatus.FAILED
            and result.terminal_status is not TerminalSearchStatus.STALE
            and self._is_result_current(account_id, conversation_id, result)
        )
        if result.terminal_status is TerminalSearchStatus.STALE or (
            result.status is not SearchExecutionStatus.FAILED and not is_current
        ):
            stale_reply = AgentReply(
                status=ReplyStatus.STALE,
                intent_source=intent_source,
                path=result.path,
                reason="STALE_SUPERSEDED",
                query_id=result.query_id,
                generation=result.generation,
                preference_revision=result.preference_revision,
                tool_results=(),
                cards=(),
                links=(),
                facts={},
                explanation=failure_summary(ToolStatus.STALE),
                message=failure_summary(ToolStatus.STALE),
            )
            self._persist_turn_assistant(
                account_id,
                conversation_id,
                key,
                stale_reply.visible_text,
                {
                    "agent_turn": True,
                    "kind": "search",
                    "query_id": result.query_id,
                    "generation": result.generation,
                    "preference_revision": result.preference_revision,
                    "reply_status": stale_reply.status.value,
                },
            )
            return stale_reply

        reply_status = self._reply_status_for_result(result)
        cards: tuple[ResultCard, ...] = ()
        if (
            reply_status is ReplyStatus.SUCCESS
            and result.status is SearchExecutionStatus.COMPLETED
        ):
            reliable, other = self._adapters.results.build_cards(result)
            cards = (*reliable, *other)
        links = render_links(tool_results)
        facts: dict[str, Any] = {}
        if reply_status is ReplyStatus.SUCCESS:
            facts["search_path"] = result.path.value
            facts["recognized_ingredients"] = list(
                result.recognized_ingredient_names
            )
            if result.snapshot_version:
                facts["snapshot_version"] = result.snapshot_version
            if result.relaxation_proposal_id:
                facts["relaxation_proposal_id"] = result.relaxation_proposal_id
        if links:
            facts["links"] = list(links)

        if use_model_phrasing and free_form_context is not None:
            try:
                raw_explanation = self._model.phrase_explanation(
                    context=free_form_context, tool_results=tool_results
                )
            except Exception:
                raw_explanation = None
            explanation = sanitize_explanation(raw_explanation, tool_results)
        else:
            explanation = deterministic_summary(tool_results)
        if reply_status is not ReplyStatus.SUCCESS:
            message = failure_summary_from_result(reply_status, result)
        else:
            message = explanation
        reply = AgentReply(
            status=reply_status,
            intent_source=intent_source,
            path=result.path,
            reason=(
                _result_reason(result)
                if reply_status is not ReplyStatus.SUCCESS
                else None
            ),
            query_id=result.query_id,
            generation=result.generation,
            preference_revision=result.preference_revision,
            tool_results=tool_results,
            cards=cards,
            links=links,
            facts=facts,
            explanation=explanation,
            message=message,
        )
        self._persist_turn_assistant(
            account_id,
            conversation_id,
            key,
            reply.explanation or reply.message,
            {
                "idempotency_key": key,
                "agent_turn": True,
                "kind": "search",
                "query_id": result.query_id,
                "generation": result.generation,
                "preference_revision": result.preference_revision,
                "reply_status": reply.status.value,
            },
        )
        return reply

    # ------------------------------------------------------------------
    # dispatch override for SearchApplication
    # ------------------------------------------------------------------
    def _dispatch_search(
        self,
        *,
        account_id: str,
        conversation_id: str,
        request: SearchStartRequest,
        generation: int,
        query_id: str,
        preferences: PreferenceState,
        idempotency_key: str,
    ) -> SearchExecutionResult:
        envelope = RequestEnvelope(
            account_id=account_id,
            conversation_id=conversation_id,
            idempotency_key=idempotency_key,
            correlation_id=f"corr-{query_id}",
            generation=generation,
            preference_revision=preferences.revision,
            query_id=query_id,
        )
        tool_results: list[ToolResult] = []
        if isinstance(request, IngredientSearchStartRequest):
            args = FindByIngredientsArgs(
                ingredients_text=request.ingredients_text,
                cuisine_id=request.cuisine_id,
                cuisine_snapshot_version=request.cuisine_snapshot_version,
            )
            ingredient_result = self._registry.dispatch(
                envelope, ToolName.FIND_BY_INGREDIENTS, args.model_dump()
            )
            tool_results.append(ingredient_result)
            result = self._result_from_ingredient_tool(
                request,
                account_id,
                conversation_id,
                generation,
                query_id,
                preferences,
                ingredient_result,
            )
        else:
            dish_result = self._registry.dispatch(
                envelope,
                ToolName.FIND_BY_DISH,
                {"recipe_name": request.recipe_name},
            )
            tool_results.append(dish_result)
            if (
                dish_result.status is ToolStatus.NO_MATCH
                and dish_result.reason == "GENUINE_LOCAL_MISS"
            ):
                web_result = self._registry.dispatch(
                    envelope,
                    ToolName.FIND_RECIPE_WEB,
                    {"recipe_name": request.recipe_name},
                )
                tool_results.append(web_result)
                result = self._result_from_web_tool(
                    request,
                    account_id,
                    conversation_id,
                    generation,
                    query_id,
                    preferences,
                    web_result,
                    dish_result,
                )
            else:
                result = self._result_from_dish_tool(
                    request,
                    account_id,
                    conversation_id,
                    generation,
                    query_id,
                    preferences,
                    dish_result,
                )

        if not self._is_turn_current(
            account_id, conversation_id, generation, preferences.revision
        ):
            result = SearchExecutionResult(
                status=SearchExecutionStatus.COMPLETED,
                terminal_status=TerminalSearchStatus.STALE,
                path=request.path,
                query_id=query_id,
                conversation_id=conversation_id,
                account_id=account_id,
                generation=generation,
                preference_revision=preferences.revision,
                snapshot_version=result.snapshot_version,
                action="STALE_SUPERSEDED",
                error_message="Preferences or search changed; rerun the search.",
            )
            tool_results = [
                ToolResult(
                    tool=(
                        tool_results[0].tool
                        if tool_results and tool_results[0].tool is not None
                        else None
                    ),
                    status=ToolStatus.STALE,
                    reason="STALE_SUPERSEDED",
                    revision_ref=RevisionRef(
                        preference_revision=preferences.revision,
                        generation=generation,
                        query_id=query_id,
                        snapshot_version=result.snapshot_version,
                    ),
                )
            ]
        if (
            result.status is SearchExecutionStatus.COMPLETED
            and result.terminal_status is TerminalSearchStatus.PREFERENCE_NO_MATCH
        ):
            result = self._attach_relaxation_proposal(
                result, preferences, query_id
            )
        results_tuple = tuple(tool_results)
        self._last_tool_results[query_id] = results_tuple
        self._last_turn_results[
            (account_id, conversation_id, idempotency_key)
        ] = results_tuple
        return result

    def _attach_relaxation_proposal(
        self,
        result: SearchExecutionResult,
        preferences: PreferenceState,
        query_id: str,
    ) -> SearchExecutionResult:
        options: list[RelaxationOption] = []
        hint = self._adapters.pop_relaxation_hint(query_id) or {}
        if preferences.diet is not DietPreference.ANY:
            options.append(
                RelaxationOption(
                    kind=RelaxationOptionKind.CLEAR_DIET,
                    current_value=preferences.diet.value,
                    proposed_value=DietPreference.ANY.value,
                    label="Change diet filter to Any",
                    evidence_note=(
                        "No local recipe meets the selected diet filter."
                        if result.path is SearchPath.INGREDIENTS
                        else "A local dish exists but does not meet the diet filter."
                    ),
                )
            )
        lowest = hint.get("lowest_verified_relaxation_calories")
        if (
            result.path is SearchPath.RECIPE_NAME
            and preferences.max_calories_per_serving is not None
            and isinstance(lowest, int)
            and lowest > preferences.max_calories_per_serving
        ):
            options.append(
                RelaxationOption(
                    kind=RelaxationOptionKind.RAISE_CALORIES,
                    current_value=preferences.max_calories_per_serving,
                    proposed_value=lowest,
                    label=f"Raise calorie limit to {lowest} kcal",
                    evidence_note=(
                        "Suggested from the lowest verified calorie value "
                        "among nearby candidates satisfying other strict filters."
                    ),
                )
            )
        if not options:
            return result
        proposal_id = f"relax-{uuid.uuid4().hex[:16]}"
        meta = {
            "proposal_id": proposal_id,
            "options": [option.model_dump(mode="json") for option in options],
            "path": result.path.value,
            "snapshot_version": result.snapshot_version or "",
            "preference_revision": preferences.revision,
            "search_generation": result.generation,
        }
        result = result.model_copy(
            update={"relaxation_proposal_id": proposal_id}
        )
        return result.model_copy(
            update={"_pending_proposal_meta": meta}  # type: ignore[call-arg]
        )

    # ------------------------------------------------------------------
    # tool result mapping
    # ------------------------------------------------------------------
    def _result_from_ingredient_tool(
        self,
        request: IngredientSearchStartRequest,
        account_id: str,
        conversation_id: str,
        generation: int,
        query_id: str,
        preferences: PreferenceState,
        tool_result: ToolResult,
    ) -> SearchExecutionResult:
        if tool_result.status is ToolStatus.SUCCESS and tool_result.data:
            parsed = self._parse_search_result(tool_result.data)
            if parsed is not None:
                return parsed
            return SearchExecutionResult(
                status=SearchExecutionStatus.COMPLETED,
                terminal_status=TerminalSearchStatus.SUCCESS,
                path=SearchPath.INGREDIENTS,
                query_id=query_id,
                conversation_id=conversation_id,
                account_id=account_id,
                generation=generation,
                preference_revision=preferences.revision,
                snapshot_version=tool_result.revision_ref.snapshot_version,
                action="SHOW_RESULTS",
            )
        terminal, action, message = _ingredient_terminal(tool_result)
        return SearchExecutionResult(
            status=SearchExecutionStatus.COMPLETED,
            terminal_status=terminal,
            path=SearchPath.INGREDIENTS,
            query_id=query_id,
            conversation_id=conversation_id,
            account_id=account_id,
            generation=generation,
            preference_revision=preferences.revision,
            snapshot_version=tool_result.revision_ref.snapshot_version,
            action=action,
            error_message=message,
        )

    def _result_from_dish_tool(
        self,
        request: RecipeNameSearchStartRequest,
        account_id: str,
        conversation_id: str,
        generation: int,
        query_id: str,
        preferences: PreferenceState,
        tool_result: ToolResult,
    ) -> SearchExecutionResult:
        if tool_result.status is ToolStatus.SUCCESS and tool_result.data:
            parsed = self._parse_search_result(tool_result.data)
            if parsed is not None:
                return parsed
            return SearchExecutionResult(
                status=SearchExecutionStatus.COMPLETED,
                terminal_status=TerminalSearchStatus.SUCCESS,
                path=SearchPath.RECIPE_NAME,
                query_id=query_id,
                conversation_id=conversation_id,
                account_id=account_id,
                generation=generation,
                preference_revision=preferences.revision,
                snapshot_version=tool_result.revision_ref.snapshot_version,
                action="SHOW_RESULTS",
            )
        terminal, status, action = _dish_terminal(tool_result)
        return SearchExecutionResult(
            status=status,
            terminal_status=terminal,
            path=SearchPath.RECIPE_NAME,
            query_id=query_id,
            conversation_id=conversation_id,
            account_id=account_id,
            generation=generation,
            preference_revision=preferences.revision,
            snapshot_version=tool_result.revision_ref.snapshot_version,
            action=action,
            error_message=(
                "Recipe catalogue is temporarily unavailable."
                if terminal is TerminalSearchStatus.FAILED
                else _failure_text(tool_result.status)
            ),
        )

    def _result_from_web_tool(
        self,
        request: RecipeNameSearchStartRequest,
        account_id: str,
        conversation_id: str,
        generation: int,
        query_id: str,
        preferences: PreferenceState,
        tool_result: ToolResult,
        dish_result: ToolResult,
    ) -> SearchExecutionResult:
        snapshot = (
            tool_result.revision_ref.snapshot_version
            or dish_result.revision_ref.snapshot_version
        )
        if tool_result.status is ToolStatus.SUCCESS and tool_result.data:
            raw_candidates = tool_result.data.get("web_candidates")
            candidates: list[WebCandidateResult] = []
            if isinstance(raw_candidates, list):
                for raw in raw_candidates:
                    try:
                        candidates.append(
                            WebCandidateResult.model_validate(raw)
                        )
                    except ValidationError:
                        continue
            if candidates:
                return SearchExecutionResult(
                    status=SearchExecutionStatus.COMPLETED,
                    terminal_status=TerminalSearchStatus.SUCCESS,
                    path=SearchPath.RECIPE_NAME,
                    query_id=query_id,
                    conversation_id=conversation_id,
                    account_id=account_id,
                    generation=generation,
                    preference_revision=preferences.revision,
                    snapshot_version=snapshot,
                    action=(
                        "SHOW_OTHER_POSSIBILITIES"
                        if all(item.unverified for item in candidates)
                        else "SHOW_RESULTS"
                    ),
                    web_candidates=tuple(candidates),
                )
            return SearchExecutionResult(
                status=SearchExecutionStatus.COMPLETED,
                terminal_status=TerminalSearchStatus.WEB_INVALID_EXTRACTION,
                path=SearchPath.RECIPE_NAME,
                query_id=query_id,
                conversation_id=conversation_id,
                account_id=account_id,
                generation=generation,
                preference_revision=preferences.revision,
                snapshot_version=snapshot,
                action="SHOW_WEB_FAILURE",
                error_message="Web results could not be validated as a recipe.",
            )
        if tool_result.status is ToolStatus.NO_MATCH:
            return SearchExecutionResult(
                status=SearchExecutionStatus.COMPLETED,
                terminal_status=TerminalSearchStatus.WEB_NO_RESULTS,
                path=SearchPath.RECIPE_NAME,
                query_id=query_id,
                conversation_id=conversation_id,
                account_id=account_id,
                generation=generation,
                preference_revision=preferences.revision,
                snapshot_version=snapshot,
                action="SHOW_NO_MATCH",
                error_message="No web recipes were found for that dish.",
            )
        if tool_result.status is ToolStatus.PROVIDER_FAILURE:
            terminal = TerminalSearchStatus.WEB_PROVIDER_FAILURE
            message = "The web recipe provider is temporarily unavailable."
            action = "SHOW_WEB_FAILURE"
        elif tool_result.status is ToolStatus.VALIDATION_ERROR:
            terminal = (
                TerminalSearchStatus.WEB_INVALID_EXTRACTION
                if tool_result.reason == "WEB_INVALID_EXTRACTION"
                else TerminalSearchStatus.VALIDATION_ERROR
            )
            message = "Web results could not be validated as a recipe."
            action = "SHOW_WEB_FAILURE"
        elif tool_result.status is ToolStatus.STALE:
            terminal = TerminalSearchStatus.STALE
            message = "These results are stale; rerun the search."
            action = "STALE"
        elif tool_result.status is ToolStatus.UNAUTHORIZED:
            terminal = TerminalSearchStatus.UNAVAILABLE
            message = "You are not authorized to access that conversation."
            action = "REQUIRE_SIGN_IN"
        else:
            terminal = TerminalSearchStatus.WEB_FALLBACK_UNAVAILABLE
            message = "No local match was found and web fallback is unavailable."
            action = "SHOW_WEB_UNAVAILABLE"
        return SearchExecutionResult(
            status=SearchExecutionStatus.COMPLETED,
            terminal_status=terminal,
            path=SearchPath.RECIPE_NAME,
            query_id=query_id,
            conversation_id=conversation_id,
            account_id=account_id,
            generation=generation,
            preference_revision=preferences.revision,
            snapshot_version=snapshot,
            action=action,
            error_message=message,
        )

    def _parse_search_result(
        self, data: Mapping[str, Any]
    ) -> SearchExecutionResult | None:
        raw = data.get("search_result")
        if not isinstance(raw, Mapping):
            ref = data.get("search_result_ref")
            raw = self._adapters.pop_search_result(ref) if isinstance(ref, str) else None
        if not isinstance(raw, Mapping):
            return None
        try:
            return SearchExecutionResult.model_validate(raw)
        except ValidationError:
            return None

    # ------------------------------------------------------------------
    # currentness / status helpers
    # ------------------------------------------------------------------
    def _authorize_conversation(self, account_id: str, conversation_id: str) -> bool:
        try:
            self._conversations.get(account_id, conversation_id)
            return True
        except Exception:
            return False

    def _is_turn_current(
        self,
        account_id: str,
        conversation_id: str,
        generation: int,
        preference_revision: int,
    ) -> bool:
        try:
            conversation = self._conversations.get(account_id, conversation_id)
            prefs = self._preferences.get(account_id, conversation_id)
        except Exception:
            return False
        return (
            conversation.active_generation == generation
            and prefs.revision == preference_revision
        )

    def _is_result_current(
        self,
        account_id: str,
        conversation_id: str,
        result: SearchExecutionResult,
    ) -> bool:
        if result.generation <= 0:
            return False
        return self._is_turn_current(
            account_id,
            conversation_id,
            result.generation,
            result.preference_revision,
        )

    @staticmethod
    def _reply_status_for_result(result: SearchExecutionResult) -> ReplyStatus:
        if result.status is SearchExecutionStatus.IN_PROGRESS:
            return ReplyStatus.IN_PROGRESS
        if result.status is SearchExecutionStatus.FAILED:
            return ReplyStatus.PROVIDER_FAILURE
        terminal = result.terminal_status
        if terminal is TerminalSearchStatus.SUCCESS:
            return ReplyStatus.SUCCESS
        if terminal in {
            TerminalSearchStatus.NO_MATCH,
            TerminalSearchStatus.PREFERENCE_NO_MATCH,
            TerminalSearchStatus.NO_PLAUSIBLE_LOCAL_MATCH,
            TerminalSearchStatus.WEB_NO_RESULTS,
        }:
            return ReplyStatus.NO_MATCH
        if terminal is TerminalSearchStatus.VALIDATION_ERROR:
            return ReplyStatus.VALIDATION_ERROR
        if terminal in {
            TerminalSearchStatus.WEB_PROVIDER_FAILURE,
        }:
            return ReplyStatus.PROVIDER_FAILURE
        if terminal in {
            TerminalSearchStatus.WEB_INVALID_EXTRACTION,
        }:
            return ReplyStatus.VALIDATION_ERROR
        if terminal is TerminalSearchStatus.FAILED:
            return ReplyStatus.PROVIDER_FAILURE
        if terminal is TerminalSearchStatus.STALE:
            return ReplyStatus.STALE
        if terminal in {
            TerminalSearchStatus.WEB_FALLBACK_UNAVAILABLE,
            TerminalSearchStatus.UNAVAILABLE,
        }:
            return ReplyStatus.UNAVAILABLE
        return ReplyStatus.UNAVAILABLE

    @staticmethod
    def _reply_status_for_tool(result: ToolResult) -> ReplyStatus:
        if result.status is ToolStatus.SUCCESS:
            return ReplyStatus.SUCCESS
        if result.status is ToolStatus.NO_MATCH:
            return ReplyStatus.NO_MATCH
        if result.status is ToolStatus.VALIDATION_ERROR:
            return ReplyStatus.VALIDATION_ERROR
        if result.status is ToolStatus.UNAUTHORIZED:
            return ReplyStatus.UNAUTHORIZED
        if result.status is ToolStatus.PROVIDER_FAILURE:
            return ReplyStatus.PROVIDER_FAILURE
        if result.status is ToolStatus.STALE:
            return ReplyStatus.STALE
        return ReplyStatus.UNAVAILABLE

    # ------------------------------------------------------------------
    # message persistence
    # ------------------------------------------------------------------
    def _turn_exists(
        self, account_id: str, conversation_id: str, key: str
    ) -> bool:
        try:
            messages = self._conversations.history(account_id, conversation_id)
        except Exception:
            return False
        return any(
            message.role is MessageRole.ASSISTANT
            and message.metadata.get("agent_turn_key") == key
            for message in messages
        )

    def _persist_turn_assistant(
        self,
        account_id: str,
        conversation_id: str,
        key: str,
        content: str,
        metadata: Mapping[str, Any],
    ) -> None:
        if not self._persist_messages:
            return
        if self._turn_exists(account_id, conversation_id, key):
            return
        try:
            self._conversations.append_message(
                account_id,
                conversation_id,
                MessageRole.ASSISTANT,
                content[:8000],
                {**dict(metadata), "agent_turn_key": key},
            )
        except Exception:
            # Message persistence must not turn a completed bounded reply into
            # a provider failure; the UI still receives the validated reply.
            return

    def _persist_chat_turn(
        self,
        account_id: str,
        conversation_id: str,
        key: str,
        *,
        user_text: str,
        assistant_text: str,
        metadata: Mapping[str, Any],
    ) -> None:
        if not self._persist_messages:
            return
        if self._turn_exists(account_id, conversation_id, key):
            return
        try:
            messages = self._conversations.history(account_id, conversation_id)
            user_exists = any(
                message.role is MessageRole.USER
                and message.metadata.get("agent_chat_key") == key
                for message in messages
            )
            if not user_exists:
                self._conversations.append_message(
                    account_id,
                    conversation_id,
                    MessageRole.USER,
                    user_text[:8000],
                    {"agent_chat_key": key},
                )
            self._conversations.append_message(
                account_id,
                conversation_id,
                MessageRole.ASSISTANT,
                assistant_text[:8000],
                {**dict(metadata), "agent_turn_key": key},
            )
        except Exception:
            return


# ----------------------------------------------------------------------
# pure mapping helpers
# ----------------------------------------------------------------------
def _ingredient_terminal(
    result: ToolResult,
) -> tuple[TerminalSearchStatus, str, str]:
    if result.status is ToolStatus.NO_MATCH:
        if result.reason == "PREFERENCE_NO_MATCH":
            return (
                TerminalSearchStatus.PREFERENCE_NO_MATCH,
                "ASK_TO_RELAX_PREFERENCE",
                "No local recipe meets the current strict filters.",
            )
        if result.reason == "CUISINE_NO_MATCH":
            return (
                TerminalSearchStatus.NO_MATCH,
                "OFFER_CUISINE_BROADENING",
                "No matching recipes for that cuisine.",
            )
        return (
            TerminalSearchStatus.NO_MATCH,
            "SHOW_NO_MATCH",
            "No recipes matched those ingredients.",
        )
    if result.status is ToolStatus.VALIDATION_ERROR:
        return (
            TerminalSearchStatus.VALIDATION_ERROR,
            "CORRECT_INGREDIENTS",
            "Please correct the ingredient list.",
        )
    if result.status is ToolStatus.STALE:
        return (
            TerminalSearchStatus.STALE,
            "REFRESH_CATALOGUE",
            "The recipe catalogue changed; refresh and try again.",
        )
    if result.status is ToolStatus.UNAUTHORIZED:
        return (
            TerminalSearchStatus.UNAVAILABLE,
            "REQUIRE_SIGN_IN",
            "You are not authorized to search this conversation.",
        )
    if result.status is ToolStatus.PROVIDER_FAILURE:
        return (
            TerminalSearchStatus.FAILED,
            "SHOW_FAILURE",
            "Recipe search is temporarily unavailable.",
        )
    return (
        TerminalSearchStatus.UNAVAILABLE,
        "SHOW_UNAVAILABLE",
        "Recipe catalogue is temporarily unavailable.",
    )


def _dish_terminal(
    result: ToolResult,
) -> tuple[TerminalSearchStatus, SearchExecutionStatus, str]:
    if result.status is ToolStatus.NO_MATCH:
        if result.reason == "PREFERENCE_NO_MATCH":
            return (
                TerminalSearchStatus.PREFERENCE_NO_MATCH,
                SearchExecutionStatus.COMPLETED,
                "ASK_TO_RELAX_PREFERENCE",
            )
        return (
            TerminalSearchStatus.NO_MATCH,
            SearchExecutionStatus.COMPLETED,
            "SHOW_NO_MATCH",
        )
    if result.status is ToolStatus.VALIDATION_ERROR:
        return (
            TerminalSearchStatus.VALIDATION_ERROR,
            SearchExecutionStatus.COMPLETED,
            "CORRECT_RECIPE_NAME",
        )
    if result.status is ToolStatus.STALE:
        return (
            TerminalSearchStatus.STALE,
            SearchExecutionStatus.COMPLETED,
            "REFRESH_CATALOGUE",
        )
    if result.status is ToolStatus.UNAUTHORIZED:
        return (
            TerminalSearchStatus.UNAVAILABLE,
            SearchExecutionStatus.COMPLETED,
            "REQUIRE_SIGN_IN",
        )
    if result.status is ToolStatus.PROVIDER_FAILURE:
        return (
            TerminalSearchStatus.FAILED,
            SearchExecutionStatus.FAILED,
            "SHOW_FAILURE",
        )
    if result.status is ToolStatus.UNAVAILABLE:
        return (
            TerminalSearchStatus.UNAVAILABLE,
            SearchExecutionStatus.COMPLETED,
            "SHOW_UNAVAILABLE",
        )
    return (
        TerminalSearchStatus.FAILED,
        SearchExecutionStatus.FAILED,
        "SHOW_FAILURE",
    )


def _failure_text(status: ToolStatus) -> str:
    if status is ToolStatus.NO_MATCH:
        return "No matches were found."
    if status is ToolStatus.VALIDATION_ERROR:
        return "The request could not be validated."
    if status is ToolStatus.UNAUTHORIZED:
        return "You are not authorized to access that conversation."
    if status is ToolStatus.PROVIDER_FAILURE:
        return "The external provider is temporarily unavailable."
    if status is ToolStatus.STALE:
        return "Results are stale; rerun the search."
    return "The recipe service is temporarily unavailable."


def failure_summary_from_result(
    reply_status: ReplyStatus, result: SearchExecutionResult
) -> str:
    if reply_status is ReplyStatus.NO_MATCH:
        if result.terminal_status is TerminalSearchStatus.PREFERENCE_NO_MATCH:
            return "No local recipe meets the current strict filters."
        if result.terminal_status is TerminalSearchStatus.WEB_NO_RESULTS:
            return "No web recipes were found for that dish."
        return "No matching recipes were found."
    if reply_status is ReplyStatus.VALIDATION_ERROR:
        return result.error_message or "The request could not be validated."
    if reply_status is ReplyStatus.UNAUTHORIZED:
        return "You are not authorized to access that conversation."
    if reply_status is ReplyStatus.PROVIDER_FAILURE:
        return result.error_message or "The recipe provider is temporarily unavailable."
    if reply_status is ReplyStatus.STALE:
        return "These results are stale; rerun the search."
    if result.terminal_status is TerminalSearchStatus.WEB_FALLBACK_UNAVAILABLE:
        return "No local match was found and web fallback is unavailable."
    return result.error_message or "The recipe service is temporarily unavailable."


def _result_reason(result: SearchExecutionResult) -> str | None:
    terminal = result.terminal_status
    if terminal is None:
        return None
    if terminal is TerminalSearchStatus.PREFERENCE_NO_MATCH:
        return "PREFERENCE_NO_MATCH"
    if terminal is TerminalSearchStatus.NO_MATCH:
        return "NO_MATCH"
    if terminal is TerminalSearchStatus.STALE:
        return "STALE"
    if terminal is TerminalSearchStatus.VALIDATION_ERROR:
        return "VALIDATION_ERROR"
    if terminal is TerminalSearchStatus.WEB_NO_RESULTS:
        return "WEB_NO_RESULTS"
    if terminal is TerminalSearchStatus.WEB_PROVIDER_FAILURE:
        return "WEB_PROVIDER_FAILURE"
    if terminal is TerminalSearchStatus.WEB_INVALID_EXTRACTION:
        return "WEB_INVALID_EXTRACTION"
    if terminal is TerminalSearchStatus.WEB_FALLBACK_UNAVAILABLE:
        return "WEB_FALLBACK_UNAVAILABLE"
    if terminal is TerminalSearchStatus.UNAVAILABLE:
        return "UNAVAILABLE"
    if terminal in {
        TerminalSearchStatus.FAILED,
        TerminalSearchStatus.NO_PLAUSIBLE_LOCAL_MATCH,
    }:
        return terminal.value
    return None


def detail_detail_path(detail: RecipeDetailView | None) -> SearchPath | None:
    return None


__all__ = [
    "AgentService",
    "failure_summary_from_result",
]

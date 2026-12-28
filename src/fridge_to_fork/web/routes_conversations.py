"""Conversation, search/chat, results, relaxation, and recipe detail routes."""

from __future__ import annotations

import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import ValidationError

from ..accounts.contracts import AccountContext
from ..agent_tools.contracts import AgentReply
from ..conversations.service import (
    ConversationNotFoundError,
    ConversationStorageError,
    ConversationValidationError,
)
from ..preferences.service import (
    PreferenceRevisionConflict,
    PreferenceStorageError,
    PreferenceUpdate,
    PreferenceValidationError,
)
from ..demo_seed import catalogue_status
from ..recipes.service import (
    DetailStorageError,
    SelectionError,
    SelectionExpiredError,
    SelectionNotFoundError,
)
from ..search_results.contracts import ResultCursorError, ResultStorageError
from ..search_results.service import ResultNotFoundError
from ..search_start.contracts import (
    IngredientSearchStartRequest,
    RecipeNameSearchStartRequest,
    RelaxationConfirmation,
    RelaxationOptionKind,
    SearchDispatchError,
    SearchStartError,
)
from .container import WebServices
from .http import (
    dump,
    get_services,
    require_owned_conversation,
    session_token_and_account,
)
from .schemas import (
    ConfirmRelaxationBody,
    ConversationCreateBody,
    DeleteConversationBody,
    NextPageBody,
    OpenRecipeBody,
    PreferenceUpdateBody,
    SendMessageBody,
    SubstituteBody,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/conversations", tags=["conversations"])
meta_router = APIRouter(prefix="/api", tags=["conversations"])


def _validation_message(exc: ValidationError) -> str:
    errors = exc.errors()
    if not errors:
        return "The request could not be validated."
    message = str(errors[0].get("msg") or "The request could not be validated.")
    return message.removeprefix("Value error, ")[:240]


def _idempotency_key(candidate: str | None) -> str:
    key = (candidate or "").strip()
    return key[:128] if key else f"ui-{uuid.uuid4().hex}"


def _service_http_error(exc: Exception) -> HTTPException:
    if isinstance(exc, HTTPException):
        return exc
    if isinstance(
        exc,
        (
            ConversationNotFoundError,
            ResultNotFoundError,
            SelectionNotFoundError,
            SelectionExpiredError,
        ),
    ):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, ValidationError):
        return HTTPException(status_code=400, detail=_validation_message(exc))
    if isinstance(
        exc,
        (
            ConversationValidationError,
            PreferenceValidationError,
            SelectionError,
        ),
    ):
        return HTTPException(status_code=400, detail=str(exc))
    if isinstance(exc, (PreferenceRevisionConflict, ResultCursorError)):
        return HTTPException(status_code=409, detail=str(exc))
    if isinstance(
        exc,
        (
            ConversationStorageError,
            PreferenceStorageError,
            ResultStorageError,
            SearchStartError,
            DetailStorageError,
        ),
    ):
        return HTTPException(status_code=503, detail=str(exc))
    return HTTPException(status_code=500, detail="Unexpected server error.")


def _proposal_payload(
    services: WebServices,
    account_id: str,
    conversation_id: str,
    proposal_id: str | None,
) -> dict | None:
    if not proposal_id:
        return None
    try:
        return dump(
            services.search.get_relaxation_proposal(
                account_id, conversation_id, proposal_id
            )
        )
    except (ConversationNotFoundError, SearchStartError):
        return None


def _result_bundle(
    services: WebServices,
    account_id: str,
    conversation_id: str,
    reply: AgentReply,
) -> tuple[dict | None, dict | None]:
    if not reply.query_id:
        return None, None
    try:
        state = services.search.get_result(account_id, reply.query_id)
    except (ConversationNotFoundError, SearchStartError, ValidationError):
        state = None
    try:
        page = services.results.open(account_id, reply.query_id)
    except (ResultNotFoundError, ResultStorageError) as exc:
        logger.warning("Unable to open results for query %s: %s", reply.query_id, exc)
        return None, None
    proposal_id = None
    if state is not None:
        proposal_id = state.relaxation_proposal_id
    if page.status and page.status.relaxation_proposal_id:
        proposal_id = page.status.relaxation_proposal_id
    return dump(page), _proposal_payload(
        services, account_id, conversation_id, proposal_id
    )


def _interaction_response(
    services: WebServices,
    account_id: str,
    conversation_id: str,
    reply: AgentReply,
    *,
    include_results: bool = True,
) -> dict:
    results_payload = None
    proposal_payload = None
    if include_results:
        results_payload, proposal_payload = _result_bundle(
            services, account_id, conversation_id, reply
        )
    preferences_payload = None
    conversation_payload = None
    try:
        preferences_payload = dump(
            services.preferences.get(account_id, conversation_id)
        )
    except (ConversationNotFoundError, PreferenceStorageError):
        preferences_payload = None
    try:
        conversation_payload = dump(
            services.conversations.get(account_id, conversation_id)
        )
    except (ConversationNotFoundError, ConversationStorageError):
        conversation_payload = None
    return {
        "reply": dump(reply),
        "results": results_payload,
        "relaxation_proposal": proposal_payload,
        "preferences": preferences_payload,
        "conversation": conversation_payload,
    }


@router.get("")
def list_conversations(
    request: Request,
    auth: tuple[str, AccountContext] = Depends(session_token_and_account),
) -> dict:
    services = get_services(request)
    _token, context = auth
    try:
        conversations = services.conversations.list_for_account(
            context.account_id
        )
    except Exception as exc:
        raise _service_http_error(exc) from exc
    return {"conversations": [dump(item) for item in conversations]}


@router.post("")
def create_conversation(
    body: ConversationCreateBody,
    request: Request,
    auth: tuple[str, AccountContext] = Depends(session_token_and_account),
) -> dict:
    services = get_services(request)
    _token, context = auth
    try:
        conversation = services.conversations.create(
            context.account_id, title=body.title
        )
        preferences = services.preferences.get(
            context.account_id, conversation.conversation_id
        )
    except Exception as exc:
        raise _service_http_error(exc) from exc
    return {
        "conversation": dump(conversation),
        "preferences": dump(preferences),
        "messages": [],
    }


@router.get("/{conversation_id}")
def get_conversation(
    conversation_id: str,
    request: Request,
    auth: tuple[str, AccountContext] = Depends(session_token_and_account),
) -> dict:
    services = get_services(request)
    _token, context = auth
    try:
        conversation = require_owned_conversation(
            services, context.account_id, conversation_id
        )
        messages = services.conversations.history(
            context.account_id, conversation_id
        )
        preferences = services.preferences.get(
            context.account_id, conversation_id
        )
    except Exception as exc:
        raise _service_http_error(exc) from exc
    return {
        "conversation": dump(conversation),
        "messages": [dump(item) for item in messages],
        "preferences": dump(preferences),
    }


@router.delete("/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    body: DeleteConversationBody,
    request: Request,
    auth: tuple[str, AccountContext] = Depends(session_token_and_account),
) -> dict:
    services = get_services(request)
    _token, context = auth
    try:
        result = services.conversations.delete_conversation(
            context.account_id, conversation_id, confirm=body.confirm
        )
    except Exception as exc:
        raise _service_http_error(exc) from exc
    return {"result": dump(result)}


@router.post("/{conversation_id}/messages")
def send_message(
    conversation_id: str,
    body: SendMessageBody,
    request: Request,
    auth: tuple[str, AccountContext] = Depends(session_token_and_account),
) -> dict:
    services = get_services(request)
    _token, context = auth
    try:
        require_owned_conversation(services, context.account_id, conversation_id)
        key = _idempotency_key(body.idempotency_key)
        if body.mode == "free":
            if not (body.text or "").strip():
                raise HTTPException(
                    status_code=400, detail="Enter a message before sending."
                )
            reply = services.agent.submit_free_form(
                context.account_id,
                conversation_id,
                body.text or "",
                idempotency_key=key,
                expected_preference_revision=body.expected_preference_revision,
            )
        elif body.mode == "ingredients":
            start_request = IngredientSearchStartRequest(
                ingredients_text=body.ingredients_text or body.text or "",
                cuisine_id=body.cuisine_id,
                cuisine_snapshot_version=body.cuisine_snapshot_version,
            )
            reply = services.agent.submit_typed(
                context.account_id,
                conversation_id,
                start_request,
                idempotency_key=key,
                expected_preference_revision=body.expected_preference_revision,
            )
        else:
            name = body.recipe_name or body.text or ""
            if not name.strip():
                raise HTTPException(
                    status_code=400, detail="Enter a dish name before searching."
                )
            start_request = RecipeNameSearchStartRequest(recipe_name=name)
            reply = services.agent.submit_typed(
                context.account_id,
                conversation_id,
                start_request,
                idempotency_key=key,
                expected_preference_revision=body.expected_preference_revision,
            )
        return _interaction_response(
            services, context.account_id, conversation_id, reply
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise _service_http_error(exc) from exc


@router.get("/{conversation_id}/queries/{query_id}")
def open_query(
    conversation_id: str,
    query_id: str,
    request: Request,
    auth: tuple[str, AccountContext] = Depends(session_token_and_account),
) -> dict:
    services = get_services(request)
    _token, context = auth
    try:
        require_owned_conversation(services, context.account_id, conversation_id)
        state = services.search.get_result(context.account_id, query_id)
        page = services.results.open(context.account_id, query_id)
        proposal_id = (
            page.status.relaxation_proposal_id
            or state.relaxation_proposal_id
        )
    except Exception as exc:
        raise _service_http_error(exc) from exc
    return {
        "results": dump(page),
        "relaxation_proposal": _proposal_payload(
            services, context.account_id, conversation_id, proposal_id
        ),
    }


@router.post("/{conversation_id}/queries/{query_id}/next-page")
def next_result_page(
    conversation_id: str,
    query_id: str,
    body: NextPageBody,
    request: Request,
    auth: tuple[str, AccountContext] = Depends(session_token_and_account),
) -> dict:
    services = get_services(request)
    _token, context = auth
    try:
        require_owned_conversation(services, context.account_id, conversation_id)
        page = services.results.next_page(
            context.account_id, query_id, body.cursor
        )
    except Exception as exc:
        raise _service_http_error(exc) from exc
    return {"results": dump(page)}


@router.post("/{conversation_id}/queries/{query_id}/relaxation/{proposal_id}/confirm")
def confirm_relaxation(
    conversation_id: str,
    query_id: str,
    proposal_id: str,
    body: ConfirmRelaxationBody,
    request: Request,
    auth: tuple[str, AccountContext] = Depends(session_token_and_account),
) -> dict:
    services = get_services(request)
    _token, context = auth
    try:
        require_owned_conversation(services, context.account_id, conversation_id)
        try:
            option_kind = RelaxationOptionKind(body.option_kind)
        except ValueError as exc:
            raise HTTPException(
                status_code=400, detail="Unsupported relaxation option."
            ) from exc
        proposal = services.search.get_relaxation_proposal(
            context.account_id, conversation_id, proposal_id
        )
        if proposal.status != "open":
            raise HTTPException(
                status_code=409,
                detail="This relaxation option is no longer available.",
            )
        updated = services.search.confirm_relaxation(
            context.account_id,
            conversation_id,
            RelaxationConfirmation(
                proposal_id=proposal_id,
                option_kind=option_kind,
                expected_preference_revision=proposal.preference_revision,
                expected_generation=proposal.search_generation,
                expected_snapshot_version=proposal.snapshot_version,
            ),
        )
        reply = services.agent.rerun_active_search(
            context.account_id,
            conversation_id,
            expected_preference_revision=updated.revision,
            idempotency_key=f"relax-{proposal_id}-{uuid.uuid4().hex[:12]}",
        )
        payload = _interaction_response(
            services, context.account_id, conversation_id, reply
        )
        if not reply.query_id:
            payload["results"] = None
        payload["relaxation_proposal"] = None
        payload["preferences"] = dump(updated)
        return payload
    except HTTPException:
        raise
    except Exception as exc:
        raise _service_http_error(exc) from exc


@router.post("/{conversation_id}/relaxation/{proposal_id}/decline")
def decline_relaxation(
    conversation_id: str,
    proposal_id: str,
    request: Request,
    auth: tuple[str, AccountContext] = Depends(session_token_and_account),
) -> dict:
    services = get_services(request)
    _token, context = auth
    try:
        require_owned_conversation(services, context.account_id, conversation_id)
        proposal = services.search.decline_relaxation(
            context.account_id, conversation_id, proposal_id
        )
    except Exception as exc:
        raise _service_http_error(exc) from exc
    return {"relaxation_proposal": dump(proposal)}


@router.post("/{conversation_id}/recipes/open")
def open_recipe(
    conversation_id: str,
    body: OpenRecipeBody,
    request: Request,
    auth: tuple[str, AccountContext] = Depends(session_token_and_account),
) -> dict:
    services = get_services(request)
    _token, context = auth
    try:
        require_owned_conversation(services, context.account_id, conversation_id)
        reply = services.agent.open_recipe(
            context.account_id,
            conversation_id,
            query_id=body.query_id,
            candidate_id=body.candidate_id,
            substitute_ingredient=body.substitute_ingredient,
            idempotency_key=_idempotency_key(body.idempotency_key),
        )
    except Exception as exc:
        raise _service_http_error(exc) from exc
    return {"reply": dump(reply)}


@router.post("/{conversation_id}/recipes/{handle_id}/substitute")
def suggest_substitute(
    conversation_id: str,
    handle_id: str,
    body: SubstituteBody,
    request: Request,
    auth: tuple[str, AccountContext] = Depends(session_token_and_account),
) -> dict:
    services = get_services(request)
    _token, context = auth
    try:
        require_owned_conversation(services, context.account_id, conversation_id)
        reply = services.agent.suggest_substitute(
            context.account_id,
            conversation_id,
            handle_id=handle_id,
            ingredient=body.ingredient,
            idempotency_key=_idempotency_key(body.idempotency_key),
        )
    except Exception as exc:
        raise _service_http_error(exc) from exc
    return {"reply": dump(reply)}


@router.put("/{conversation_id}/preferences")
def update_preferences(
    conversation_id: str,
    body: PreferenceUpdateBody,
    request: Request,
    auth: tuple[str, AccountContext] = Depends(session_token_and_account),
) -> dict:
    services = get_services(request)
    _token, context = auth
    try:
        require_owned_conversation(services, context.account_id, conversation_id)
        provided = body.model_fields_set
        fields: dict = {}
        if "diet" in provided and body.diet is not None:
            fields["diet"] = body.diet
        if (
            "max_calories_per_serving" in provided
            and body.max_calories_per_serving is not None
        ):
            fields["max_calories_per_serving"] = body.max_calories_per_serving
        if "nutrition_goal" in provided and body.nutrition_goal is not None:
            fields["nutrition_goal"] = body.nutrition_goal
        if body.clear_fields:
            fields["clear_fields"] = tuple(body.clear_fields)
        update = PreferenceUpdate.model_validate(fields)
        reply = services.agent.update_preferences(
            context.account_id,
            conversation_id,
            body.expected_revision,
            update,
            idempotency_key=f"pref-{uuid.uuid4().hex}",
        )
        payload = _interaction_response(
            services, context.account_id, conversation_id, reply
        )
        if not reply.query_id:
            payload["results"] = None
        return payload
    except HTTPException:
        raise
    except ValidationError as exc:
        raise HTTPException(
            status_code=400, detail=_validation_message(exc)
        ) from exc
    except Exception as exc:
        raise _service_http_error(exc) from exc


def _effective_seed_status(services: WebServices) -> dict:
    snapshot = services.seed.snapshot()
    if snapshot.get("state") != "idle":
        return snapshot
    catalogue = catalogue_status(services.database_url)
    ready = bool(catalogue["available"] and catalogue["roles_ready"])
    return {
        "state": "ready" if ready else "running",
        "message": (
            "Recipe catalogue ready."
            if ready
            else "Preparing the recipe catalogue for first use."
        ),
        **catalogue,
    }


@meta_router.get("/meta")
def meta(request: Request) -> dict:
    services = get_services(request)
    try:
        cuisines = services.search.cuisine_options()
    except Exception:
        cuisines = None
    return {
        "app_env": services.settings.app_env,
        "dev_inbox_enabled": services.dev_inbox_enabled,
        "seed": _effective_seed_status(services),
        "cuisines": dump(cuisines) if cuisines is not None else None,
    }


@meta_router.get("/meta/status")
def meta_status(request: Request) -> dict:
    services = get_services(request)
    return {"seed": _effective_seed_status(services)}


@meta_router.get("/export")
def export_history(
    request: Request,
    conversation_id: str | None = Query(default=None),
    auth: tuple[str, AccountContext] = Depends(session_token_and_account),
) -> dict:
    services = get_services(request)
    _token, context = auth
    try:
        return services.conversations.export_history(
            context.account_id, conversation_id=conversation_id
        )
    except Exception as exc:
        raise _service_http_error(exc) from exc

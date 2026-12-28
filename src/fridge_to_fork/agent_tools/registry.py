"""Feature 10 deterministic tool registry, validation, authorization, and dispatch."""

from __future__ import annotations

import json
from typing import Any, Callable, Mapping, Protocol

from pydantic import BaseModel, ValidationError

from .contracts import (
    MAX_TOOL_RESULT_BYTES,
    TOOL_ARGUMENT_MODELS,
    TOOL_NAMES,
    RequestEnvelope,
    RevisionRef,
    ToolCall,
    ToolExecutionError,
    ToolName,
    ToolResult,
    ToolStatus,
)


class ToolImplementation(Protocol):
    def __call__(
        self, envelope: RequestEnvelope, arguments: BaseModel
    ) -> ToolResult: ...


AuthorizationCheck = Callable[[str, str], bool]


class ToolRegistry:
    """Single allow-listed entry point; unknown/malformed/unauthorized never dispatch."""

    def __init__(
        self,
        implementations: Mapping[ToolName | str, ToolImplementation],
        *,
        authorize: AuthorizationCheck | None = None,
    ) -> None:
        normalized: dict[ToolName, ToolImplementation] = {}
        for raw_name, implementation in implementations.items():
            try:
                tool = ToolName(raw_name)
            except ValueError as exc:
                raise ValueError(f"Unknown tool implementation: {raw_name}") from exc
            normalized[tool] = implementation
        self._implementations = normalized
        self._authorize = authorize
        self._dispatch_log: list[ToolCall] = []
        self._accepted_calls: dict[ToolName, int] = {tool: 0 for tool in TOOL_NAMES}

    @property
    def dispatch_log(self) -> tuple[ToolCall, ...]:
        return tuple(self._dispatch_log)

    def call_count(self, tool: ToolName | str) -> int:
        try:
            name = ToolName(tool)
        except ValueError:
            return 0
        return self._accepted_calls.get(name, 0)

    def dispatch(
        self,
        envelope: RequestEnvelope | Mapping[str, Any],
        tool: ToolName | str,
        arguments: Any = None,
    ) -> ToolResult:
        env = self._coerce_envelope(envelope)
        if env is None:
            return ToolResult(
                status=ToolStatus.UNAUTHORIZED,
                reason="MISSING_ENVELOPE",
                revision_ref=RevisionRef(),
            )
        # Authorization and ownership are checked before argument parsing or
        # implementation lookup so foreign requests have no side effects.
        if not self._is_authorized(env):
            return ToolResult(
                tool=_try_tool_name(tool),
                status=ToolStatus.UNAUTHORIZED,
                reason="CONVERSATION_NOT_AUTHORIZED",
                revision_ref=_revision_from_envelope(env),
            )
        try:
            parsed_tool = ToolName(tool)
        except (ValueError, TypeError):
            return ToolResult(
                status=ToolStatus.VALIDATION_ERROR,
                reason="UNKNOWN_TOOL",
                revision_ref=_revision_from_envelope(env),
            )
        argument_model = TOOL_ARGUMENT_MODELS[parsed_tool]
        if arguments is None:
            raw_arguments: Any = {}
        else:
            raw_arguments = arguments
        if not isinstance(raw_arguments, Mapping):
            return ToolResult(
                tool=parsed_tool,
                status=ToolStatus.VALIDATION_ERROR,
                reason="INVALID_ARGUMENTS",
                revision_ref=_revision_from_envelope(env),
            )
        try:
            validated = argument_model.model_validate(dict(raw_arguments))
        except (ValidationError, TypeError, ValueError):
            return ToolResult(
                tool=parsed_tool,
                status=ToolStatus.VALIDATION_ERROR,
                reason="INVALID_ARGUMENTS",
                revision_ref=_revision_from_envelope(env),
            )
        implementation = self._implementations.get(parsed_tool)
        if implementation is None:
            return ToolResult(
                tool=parsed_tool,
                status=ToolStatus.UNAVAILABLE,
                reason="TOOL_NOT_IMPLEMENTED",
                revision_ref=_revision_from_envelope(env),
            )
        self._dispatch_log.append(
            ToolCall(
                tool=parsed_tool,
                arguments=validated.model_dump(mode="json"),
                envelope_ref=env.envelope_ref,
            )
        )
        self._accepted_calls[parsed_tool] += 1
        try:
            result = implementation(env, validated)
        except ToolExecutionError as exc:
            return ToolResult(
                tool=parsed_tool,
                status=exc.status,
                reason=exc.reason[:160],
                revision_ref=_revision_from_envelope(env),
            )
        except Exception:
            return ToolResult(
                tool=parsed_tool,
                status=ToolStatus.UNAVAILABLE,
                reason="TOOL_EXCEPTION",
                revision_ref=_revision_from_envelope(env),
            )
        return self._validate_result(parsed_tool, result, env)

    def dispatch_call(
        self, envelope: RequestEnvelope | Mapping[str, Any], call: ToolCall | Mapping[str, Any]
    ) -> ToolResult:
        if isinstance(call, ToolCall):
            return self.dispatch(envelope, call.tool, call.arguments)
        if isinstance(call, Mapping):
            return self.dispatch(
                envelope, call.get("tool", ""), call.get("arguments", {})
            )
        return ToolResult(
            status=ToolStatus.VALIDATION_ERROR,
            reason="INVALID_TOOL_CALL",
            revision_ref=RevisionRef(),
        )

    def _validate_result(
        self, tool: ToolName, raw: Any, env: RequestEnvelope
    ) -> ToolResult:
        if not isinstance(raw, ToolResult):
            return ToolResult(
                tool=tool,
                status=ToolStatus.UNAVAILABLE,
                reason="INVALID_TOOL_RESULT",
                revision_ref=_revision_from_envelope(env),
            )
        result = raw
        if result.tool is None:
            result = result.model_copy(update={"tool": tool})
        elif result.tool is not tool:
            return ToolResult(
                tool=tool,
                status=ToolStatus.UNAVAILABLE,
                reason="TOOL_RESULT_MISMATCH",
                revision_ref=_revision_from_envelope(env),
            )
        if result.status is ToolStatus.SUCCESS and result.data is not None:
            try:
                serialized = json.dumps(result.data, ensure_ascii=False)
            except (TypeError, ValueError):
                return ToolResult(
                    tool=tool,
                    status=ToolStatus.UNAVAILABLE,
                    reason="TOOL_RESULT_NOT_SERIALIZABLE",
                    revision_ref=result.revision_ref,
                )
            if len(serialized.encode("utf-8")) > MAX_TOOL_RESULT_BYTES:
                return ToolResult(
                    tool=tool,
                    status=ToolStatus.UNAVAILABLE,
                    reason="TOOL_RESULT_TOO_LARGE",
                    revision_ref=result.revision_ref,
                )
        return result

    @staticmethod
    def _coerce_envelope(
        envelope: RequestEnvelope | Mapping[str, Any] | None,
    ) -> RequestEnvelope | None:
        if isinstance(envelope, RequestEnvelope):
            return envelope
        if isinstance(envelope, Mapping):
            try:
                return RequestEnvelope.model_validate(dict(envelope))
            except (ValidationError, TypeError, ValueError):
                return None
        return None

    def _is_authorized(self, envelope: RequestEnvelope) -> bool:
        if not envelope.account_id.strip() or not envelope.conversation_id.strip():
            return False
        if self._authorize is None:
            return False
        try:
            return bool(self._authorize(envelope.account_id, envelope.conversation_id))
        except Exception:
            return False


def _revision_from_envelope(envelope: RequestEnvelope) -> RevisionRef:
    return RevisionRef(
        preference_revision=envelope.preference_revision,
        generation=envelope.generation,
        query_id=envelope.query_id,
    )


def _try_tool_name(raw: Any) -> ToolName | None:
    try:
        return ToolName(raw)
    except (ValueError, TypeError):
        return None


__all__ = [
    "AuthorizationCheck",
    "ToolImplementation",
    "ToolRegistry",
]

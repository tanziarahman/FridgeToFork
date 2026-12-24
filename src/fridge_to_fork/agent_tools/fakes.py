"""Deterministic fake tool implementations for tests and demo fixtures only.

These payloads are clearly labelled fixtures and never contain real catalogue,
provider, or recipe data.
"""

from __future__ import annotations

from collections import deque
from typing import Any, Callable, Iterable, Mapping

from pydantic import BaseModel

from .contracts import (
    TOOL_NAMES,
    RequestEnvelope,
    RevisionRef,
    ToolName,
    ToolResult,
    ToolStatus,
)


def _fixture_data(tool: ToolName) -> dict[str, Any]:
    return {
        "fixture": True,
        "tool": tool.value,
        "items": [{"id": f"fixture-{tool.value}-1", "title": "Fixture item"}],
        "note": "deterministic fake tool fixture; not catalogue or provider data",
    }


FakeResponse = (
    ToolResult
    | Mapping[str, Any]
    | Exception
    | Callable[[RequestEnvelope, BaseModel], ToolResult | Mapping[str, Any]]
    | None
)


class FakeToolImplementation:
    """Scriptable fake behind the same argument/result contract as real adapters."""

    def __init__(
        self,
        tool: ToolName,
        responses: Iterable[FakeResponse] | None = None,
    ) -> None:
        self.tool = tool
        self._responses: deque[FakeResponse] = deque(responses or ())
        self.call_count = 0
        self.calls: list[tuple[RequestEnvelope, BaseModel]] = []

    @property
    def remaining(self) -> int:
        return len(self._responses)

    def __call__(
        self, envelope: RequestEnvelope, arguments: BaseModel
    ) -> ToolResult:
        self.call_count += 1
        self.calls.append((envelope, arguments))
        response: FakeResponse = (
            self._responses.popleft() if self._responses else None
        )
        if callable(response) and not isinstance(response, Exception):
            response = response(envelope, arguments)
        if isinstance(response, Exception):
            raise response
        if response is None:
            return ToolResult(
                tool=self.tool,
                status=ToolStatus.SUCCESS,
                data=_fixture_data(self.tool),
                revision_ref=RevisionRef(
                    preference_revision=envelope.preference_revision,
                    generation=envelope.generation,
                    query_id=envelope.query_id,
                ),
            )
        if isinstance(response, ToolResult):
            if response.tool is None:
                return response.model_copy(update={"tool": self.tool})
            return response
        if isinstance(response, Mapping):
            return ToolResult(
                tool=self.tool,
                status=ToolStatus.SUCCESS,
                data=dict(response),
                revision_ref=RevisionRef(
                    preference_revision=envelope.preference_revision,
                    generation=envelope.generation,
                    query_id=envelope.query_id,
                ),
            )
        raise TypeError("unsupported fake tool response")


def fake_tool_implementations(
    responses: Mapping[ToolName | str, Iterable[FakeResponse]] | None = None,
) -> dict[ToolName, FakeToolImplementation]:
    """Return all nine deterministic fakes, optionally scripted per tool."""
    scripted = {ToolName(key): value for key, value in (responses or {}).items()}
    return {
        tool: FakeToolImplementation(tool, scripted.get(tool))
        for tool in TOOL_NAMES
    }


__all__ = [
    "FakeResponse",
    "FakeToolImplementation",
    "fake_tool_implementations",
]

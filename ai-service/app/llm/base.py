from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


class LLMUnavailable(Exception):
    pass


@dataclass
class ToolCall:
    name: str
    args: dict[str, Any]
    id: str = ""


@dataclass
class Message:
    role: str  # system | user | assistant | tool
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_call_id: str = ""
    name: str = ""
    raw: Any = None  # provider-native turn, replayed verbatim (Gemini thought signatures)
    data: Any = None  # parsed tool result, used by the offline planner


@dataclass
class LLMResponse:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    raw: Any = None


class LLMProvider:
    name = "base"

    async def generate(self, messages: list[Message], tools: list[dict], max_tokens: int,
                       temperature: float) -> LLMResponse:
        raise NotImplementedError

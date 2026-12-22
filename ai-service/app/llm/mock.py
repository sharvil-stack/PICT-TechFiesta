"""Deterministic offline planner (also the fallback when a real LLM is unavailable)."""
from __future__ import annotations

from app.agent import intents, replies
from app.i18n import units as u
from app.llm.base import LLMProvider, LLMResponse, Message, ToolCall


class MockLLM(LLMProvider):
    name = "mock"

    def __init__(self, script: list[LLMResponse] | None = None, lang: str = "en") -> None:
        self.script = list(script or [])
        self.lang = lang
        self.seen: list[list[Message]] = []

    async def generate(self, messages: list[Message], tools: list[dict], max_tokens: int = 300,
                       temperature: float = 0.2) -> LLMResponse:
        self.seen.append(list(messages))
        if self.script:
            return self.script.pop(0)
        last_user = max(i for i, m in enumerate(messages) if m.role == "user")
        results = [m for m in messages[last_user:] if m.role == "tool"]
        if results:
            # For sensor questions the health check answers better than the alert list.
            names = {m.name for m in results}
            if "get_ml_estimate" in names:
                results = [m for m in results if m.name != "get_alerts"]
            return LLMResponse(text=" ".join(replies.render(m.name, m.data, self.lang) for m in results))
        calls = intents.route(messages[last_user].content)
        if not calls:
            return LLMResponse(text=u.msg("out_of_scope", self.lang))
        return LLMResponse(tool_calls=[ToolCall(n, a, f"call{i}") for i, (n, a) in enumerate(calls)])

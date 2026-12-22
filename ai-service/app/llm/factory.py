from __future__ import annotations

import logging
from datetime import date

from app.config import Settings
from app.llm.base import LLMProvider, LLMResponse, LLMUnavailable, Message
from app.llm.mock import MockLLM

log = logging.getLogger(__name__)


class Limited(LLMProvider):
    """Daily call cap for real providers."""

    def __init__(self, inner: LLMProvider, limit: int) -> None:
        self.inner, self.limit, self.name = inner, limit, inner.name
        self.day, self.count = date.today(), 0

    async def generate(self, messages: list[Message], tools: list[dict], max_tokens: int,
                       temperature: float) -> LLMResponse:
        if date.today() != self.day:
            self.day, self.count = date.today(), 0
        if self.count >= self.limit:
            log.warning("LLM daily call limit reached; using template replies")
            raise LLMUnavailable("daily call limit reached")
        self.count += 1
        return await self.inner.generate(messages, tools, max_tokens, temperature)


def make_llm(s: Settings) -> LLMProvider | None:
    """None means offline mode: the deterministic planner answers."""
    if s.llm_provider == "mock":
        return None
    if s.llm_provider == "gemini":
        from app.llm.gemini import GeminiProvider
        inner: LLMProvider = GeminiProvider(s.gemini_api_key.get_secret_value(), s.gemini_model,
                                            s.llm_timeout_s, s.gemini_thinking_level)
    else:
        from app.llm.openai_provider import OpenAIProvider
        inner = OpenAIProvider(s.openai_api_key.get_secret_value(), s.openai_model, s.openai_base_url,
                               s.llm_timeout_s)
    return Limited(inner, s.llm_daily_call_limit)


__all__ = ["make_llm", "Limited", "MockLLM"]

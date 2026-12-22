"""OpenAI Chat Completions adapter over plain httpx (no SDK needed)."""
from __future__ import annotations

import asyncio
import json

import httpx

from app.llm.base import LLMProvider, LLMResponse, LLMUnavailable, Message, ToolCall


class OpenAIProvider(LLMProvider):
    name = "openai"

    def __init__(self, api_key: str, model: str, base_url: str, timeout_s: float = 20.0) -> None:
        self.model = model
        self.http = httpx.AsyncClient(base_url=base_url, timeout=timeout_s,
                                      headers={"Authorization": f"Bearer {api_key}"})

    @staticmethod
    def _message(m: Message) -> dict:
        if m.role == "tool":
            return {"role": "tool", "tool_call_id": m.tool_call_id, "content": m.content}
        out: dict = {"role": m.role, "content": m.content}
        if m.tool_calls:
            out["tool_calls"] = [{"id": c.id, "type": "function",
                                  "function": {"name": c.name, "arguments": json.dumps(c.args)}}
                                 for c in m.tool_calls]
        return out

    async def generate(self, messages: list[Message], tools: list[dict], max_tokens: int,
                       temperature: float) -> LLMResponse:
        body: dict = {"model": self.model, "messages": [self._message(m) for m in messages],
                      # VERIFY: some models reject temperature or want max_tokens instead.
                      "max_completion_tokens": max_tokens, "temperature": temperature}
        if tools:
            body["tools"] = [{"type": "function", "function": t} for t in tools]
        for attempt in (1, 2):
            try:
                r = await self.http.post("/chat/completions", json=body)
                r.raise_for_status()
                msg = r.json()["choices"][0]["message"]
                calls = []
                for c in msg.get("tool_calls") or []:
                    try:
                        args = json.loads(c["function"]["arguments"] or "{}")
                    except ValueError:
                        args = {"_invalid_json": True}
                    calls.append(ToolCall(c["function"]["name"], args, c["id"]))
                return LLMResponse(text=(msg.get("content") or "").strip(), tool_calls=calls)
            except (httpx.HTTPError, KeyError, ValueError) as e:
                if attempt == 2:
                    raise LLMUnavailable(f"OpenAI request failed ({type(e).__name__})") from e
                await asyncio.sleep(1.0)
        raise LLMUnavailable("unreachable")

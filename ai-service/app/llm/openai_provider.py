"""OpenAI-compatible Chat Completions adapter over plain httpx (no SDK needed). Also used for Groq and xAI.

Failures are reported with the real reason (HTTP status plus the provider's own message, never the key),
because "request failed" is useless when a farmer's chat has to fall back to templates.
"""
from __future__ import annotations

import asyncio
import json
import logging

import httpx

from app.llm.base import LLMProvider, LLMResponse, LLMUnavailable, Message, ToolCall

log = logging.getLogger(__name__)
RETRY_STATUS = {429, 500, 502, 503, 504}


def _reason(r: httpx.Response) -> str:
    """Short, key-free explanation taken from the provider's JSON error body."""
    try:
        err = r.json().get("error", {})
        text = err.get("message") or err.get("code") or r.text
    except ValueError:
        text = r.text
    return f"HTTP {r.status_code}: {str(text).strip()[:240]}"


class OpenAIProvider(LLMProvider):
    name = "openai"

    def __init__(self, api_key: str, model: str, base_url: str, timeout_s: float = 20.0,
                 fallback_model: str = "") -> None:
        self.model, self.fallback_model = model, fallback_model
        self.http = httpx.AsyncClient(base_url=base_url, timeout=timeout_s,
                                      headers={"Authorization": f"Bearer {api_key}"})
        self.last_error: str = ""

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
        models = [self.model] + ([self.fallback_model] if self.fallback_model and self.fallback_model != self.model else [])
        last = "unknown error"
        for model in models:
            body: dict = {"model": model, "messages": [self._message(m) for m in messages],
                          "max_completion_tokens": max_tokens, "temperature": temperature}
            if tools:
                body["tools"] = [{"type": "function", "function": t} for t in tools]
                body["tool_choice"] = "auto"
            for attempt in (1, 2, 3):
                try:
                    r = await self.http.post("/chat/completions", json=body)
                except httpx.HTTPError as e:
                    last = f"network error ({type(e).__name__}): {e}"[:240]
                    if attempt == 3:
                        break
                    await asyncio.sleep(0.8 * attempt)
                    continue
                if r.status_code in RETRY_STATUS and attempt < 3:
                    wait = min(float(r.headers.get("retry-after", 0) or 0), 4.0) or 0.8 * attempt
                    last = _reason(r)
                    await asyncio.sleep(wait)
                    continue
                if r.status_code >= 400:
                    last = _reason(r)
                    break  # 400/401/404 will not improve by retrying the same request
                try:
                    msg = r.json()["choices"][0]["message"]
                    calls = []
                    for c in msg.get("tool_calls") or []:
                        try:
                            args = json.loads(c["function"]["arguments"] or "{}")
                        except ValueError:
                            args = {"_invalid_json": True}
                        calls.append(ToolCall(c["function"]["name"], args, c["id"]))
                    self.last_error = ""
                    return LLMResponse(text=(msg.get("content") or "").strip(), tool_calls=calls)
                except (KeyError, IndexError, ValueError) as e:
                    last = f"unreadable reply ({type(e).__name__})"
                    break
            log.warning("LLM model %s failed: %s", model, last)
            if "401" in last or "403" in last:
                break  # a different model will not fix a rejected key
        self.last_error = last
        raise LLMUnavailable(last)

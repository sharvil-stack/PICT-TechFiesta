"""Gemini adapter (official google-genai SDK). All Gemini specifics stay in this file."""
from __future__ import annotations

import asyncio
from typing import Any

from google import genai
from google.genai import types

from app.llm.base import LLMProvider, LLMResponse, LLMUnavailable, Message, ToolCall


class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(self, api_key: str, model: str, timeout_s: float = 20.0, thinking_level: str = "",
                 transport: Any = None) -> None:
        """`transport` is for tests only: an httpx2 transport the SDK sends its requests through."""
        self.model, self.timeout_s, self.thinking_level = model, timeout_s, thinking_level
        options = types.HttpOptions(timeout=int(timeout_s * 1000),
                                    async_client_args={"transport": transport} if transport else None)
        self.client = genai.Client(api_key=api_key, http_options=options)

    @staticmethod
    def _contents(messages: list[Message]) -> list[Any]:
        out: list[Any] = []
        responses: list[Any] = []
        for m in messages:
            if m.role == "tool":
                responses.append(types.Part(function_response=types.FunctionResponse(
                    id=m.tool_call_id or None, name=m.name, response={"result": m.content})))
                continue
            if responses:
                out.append(types.Content(role="user", parts=responses))
                responses = []
            if m.role == "user":
                out.append(types.Content(role="user", parts=[types.Part(text=m.content)]))
            elif m.role == "assistant":
                out.append(m.raw if m.raw is not None
                           else types.Content(role="model", parts=[types.Part(text=m.content)]))
        if responses:
            out.append(types.Content(role="user", parts=responses))
        return out

    async def generate(self, messages: list[Message], tools: list[dict], max_tokens: int,
                       temperature: float) -> LLMResponse:
        config = types.GenerateContentConfig(
            system_instruction="\n".join(m.content for m in messages if m.role == "system"),
            temperature=temperature, max_output_tokens=max_tokens,
            tools=[types.Tool(function_declarations=[types.FunctionDeclaration(
                name=t["name"], description=t["description"],
                parameters_json_schema=t["parameters"]) for t in tools])] if tools else None,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            thinking_config=(types.ThinkingConfig(thinking_level=self.thinking_level)  # VERIFY per model
                             if self.thinking_level else None))
        for attempt in (1, 2):
            try:
                response = await asyncio.wait_for(self.client.aio.models.generate_content(
                    model=self.model, contents=self._contents(messages), config=config), self.timeout_s)
                break
            except Exception as e:  # SDK raises several error families
                if attempt == 2:
                    raise LLMUnavailable(f"Gemini request failed ({type(e).__name__})") from e
                await asyncio.sleep(1.0)
        content = response.candidates[0].content if response.candidates else None
        parts = (content.parts if content else None) or []
        calls = [ToolCall(p.function_call.name, dict(p.function_call.args or {}), p.function_call.id or "")
                 for p in parts if p.function_call]
        text = "".join(p.text for p in parts if p.text and not p.thought).strip()
        if not calls and not text:
            raise LLMUnavailable("Gemini returned an empty answer (raise LLM_MAX_OUTPUT_TOKENS?)")
        return LLMResponse(text=text, tool_calls=calls, raw=content)

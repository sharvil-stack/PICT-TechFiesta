from __future__ import annotations

import json

import httpx
import pytest
import respx

from app.config import Settings, is_placeholder
from app.llm.base import LLMUnavailable, Message, ToolCall
from app.llm.factory import Limited, make_llm
from app.llm.gemini import GeminiProvider
from app.llm.mock import MockLLM
from app.llm.openai_provider import OpenAIProvider

TOOLS = [{"name": "get_today_plan", "description": "plan", "parameters": {
    "type": "object", "properties": {"zone": {"type": "string"}}, "additionalProperties": False}}]
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/test-model:generateContent"


# ---- fail fast configuration -------------------------------------------------------------------------
def test_defaults_run_offline():
    s = Settings(_env_file=None)
    s.check()
    assert (s.llm_provider, s.stt_provider, s.tts_provider) == ("mock", "mock", "mock") and s.default_language == "mr"


@pytest.mark.parametrize("cfg,missing", [
    ({"llm_provider": "gemini"}, "GEMINI_API_KEY"),
    ({"llm_provider": "gemini", "gemini_api_key": "real-key"}, "GEMINI_MODEL"),
    ({"llm_provider": "openai"}, "OPENAI_API_KEY"),
    ({"stt_provider": "sarvam"}, "SARVAM_API_KEY"),
    ({"tts_provider": "sarvam"}, "SARVAM_API_KEY"),
    ({"core_auth_mode": "service_token", "mock_core": False}, "CORE_SERVICE_TOKEN"),
])
def test_placeholder_with_real_provider_fails_with_clear_message(cfg, missing):
    with pytest.raises(RuntimeError, match=missing):
        Settings(_env_file=None, **cfg).check()


def test_real_config_passes_and_secrets_are_hidden():
    s = Settings(_env_file=None, llm_provider="gemini", gemini_api_key="abc123", gemini_model="m")
    s.check()
    assert "abc123" not in repr(s) and "abc123" not in str(s.model_dump())
    assert is_placeholder("PLACEHOLDER_X") and is_placeholder(" ") and not is_placeholder("k")


def test_factory_selects_providers():
    assert make_llm(Settings(_env_file=None)) is None
    g = make_llm(Settings(_env_file=None, llm_provider="gemini", gemini_api_key="k", gemini_model="m"))
    o = make_llm(Settings(_env_file=None, llm_provider="openai", openai_api_key="k", openai_model="m"))
    assert isinstance(g, Limited) and g.name == "gemini" and o.name == "openai"


async def test_daily_call_limit_switches_off_llm():
    class Counter(MockLLM):
        calls = 0

        async def generate(self, *a, **k):
            Counter.calls += 1
            return await super().generate(*a, **k)
    limited = Limited(Counter(), 2)
    msgs = [Message("user", "hello")]
    await limited.generate(msgs, [], 10, 0)
    await limited.generate(msgs, [], 10, 0)
    with pytest.raises(LLMUnavailable, match="limit"):
        await limited.generate(msgs, [], 10, 0)
    assert Counter.calls == 2


async def test_limit_makes_chat_fall_back_to_templates(make_app):
    class Zero(MockLLM):
        pass
    app = make_app(llm=Limited(Zero(), 0))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://ai") as c:
        r = (await c.post("/v1/chat", json={"sessionId": "l", "farmId": 1, "language": "en",
                                            "message": "Do I need to water the cane tonight?"})).json()
    assert r["degraded"] and r["reply"].startswith("Water Cane plot A at 10 pm")


# ---- Gemini adapter with mocked HTTP (the SDK uses its own bundled httpx2, so respx cannot see it) ----------
def gemini_transport(responses, seen):
    import httpx2

    def handler(request):
        seen.append(request)
        return responses.pop(0)
    return httpx2.MockTransport(handler)


async def test_gemini_function_call_roundtrip():
    import httpx2
    seen: list = []
    transport = gemini_transport([
        httpx2.Response(200, json={"candidates": [{"content": {"role": "model", "parts": [
            {"functionCall": {"name": "get_today_plan", "args": {"zone": "cane"}}}]}}]}),
        httpx2.Response(200, json={"candidates": [{"content": {"role": "model", "parts": [
            {"text": "Water at 10 pm."}]}}]})], seen)
    g = GeminiProvider("secret-key", "test-model", 5, transport=transport)
    msgs = [Message("system", "be brief"), Message("user", "plan?")]
    first = await g.generate(msgs, TOOLS, 300, 0.2)
    assert first.tool_calls[0].name == "get_today_plan" and first.tool_calls[0].args == {"zone": "cane"}
    sent = json.loads(seen[0].content)
    assert str(seen[0].url).endswith("/models/test-model:generateContent")
    assert sent["systemInstruction"]["parts"][0]["text"] == "be brief"
    assert sent["generationConfig"]["maxOutputTokens"] == 300 and sent["generationConfig"]["temperature"] == 0.2
    assert sent["tools"][0]["functionDeclarations"][0]["name"] == "get_today_plan"
    assert seen[0].headers["x-goog-api-key"] == "secret-key"
    msgs += [Message("assistant", "", first.tool_calls, raw=first.raw),
             Message("tool", "<tool_result>x</tool_result>", tool_call_id="", name="get_today_plan")]
    second = await g.generate(msgs, TOOLS, 300, 0.2)
    assert second.text == "Water at 10 pm."
    replay = json.loads(seen[1].content)["contents"]
    assert replay[1]["parts"][0]["functionCall"]["name"] == "get_today_plan"  # native turn replayed
    assert replay[2]["parts"][0]["functionResponse"]["name"] == "get_today_plan"


async def test_gemini_errors_become_llm_unavailable(monkeypatch):
    import httpx2

    async def instant(_):
        return None
    monkeypatch.setattr("app.llm.gemini.asyncio.sleep", instant)
    seen: list = []
    boom = gemini_transport([httpx2.Response(500, json={"error": {"message": "boom"}})] * 2, seen)
    with pytest.raises(LLMUnavailable):
        await GeminiProvider("k", "test-model", 5, transport=boom).generate([Message("user", "x")], [], 50, 0)
    assert len(seen) == 2  # exactly one retry
    empty = gemini_transport([httpx2.Response(200, json={"candidates": []})], [])
    with pytest.raises(LLMUnavailable, match="empty"):
        await GeminiProvider("k", "test-model", 5, transport=empty).generate([Message("user", "x")], [], 50, 0)


# ---- OpenAI adapter with mocked HTTP ------------------------------------------------------------------------
@respx.mock
async def test_openai_tool_call_and_text():
    route = respx.post("https://api.openai.com/v1/chat/completions").mock(side_effect=[
        httpx.Response(200, json={"choices": [{"message": {"content": None, "tool_calls": [{
            "id": "c1", "type": "function", "function": {"name": "get_today_plan", "arguments": '{"zone": "cane"}'}}]}}]}),
        httpx.Response(200, json={"choices": [{"message": {"content": " Water at 10 pm. "}}]})])
    o = OpenAIProvider("sk-test", "test-model", "https://api.openai.com/v1", 5)
    first = await o.generate([Message("system", "s"), Message("user", "plan?")], TOOLS, 300, 0.2)
    assert first.tool_calls == [ToolCall("get_today_plan", {"zone": "cane"}, "c1")]
    sent = json.loads(route.calls[0].request.content)
    assert sent["model"] == "test-model" and sent["max_completion_tokens"] == 300
    assert sent["tools"][0]["function"]["name"] == "get_today_plan"
    assert route.calls[0].request.headers["authorization"] == "Bearer sk-test"
    msgs = [Message("user", "plan?"), Message("assistant", "", first.tool_calls),
            Message("tool", "result", tool_call_id="c1", name="get_today_plan")]
    assert (await o.generate(msgs, TOOLS, 300, 0.2)).text == "Water at 10 pm."
    history = json.loads(route.calls[1].request.content)["messages"]
    assert history[1]["tool_calls"][0]["id"] == "c1" and history[2] == {
        "role": "tool", "tool_call_id": "c1", "content": "result"}


@respx.mock
async def test_openai_bad_arguments_and_http_errors(monkeypatch):
    async def instant(_):
        return None
    monkeypatch.setattr("app.llm.openai_provider.asyncio.sleep", instant)
    respx.post("https://api.openai.com/v1/chat/completions").mock(return_value=httpx.Response(200, json={
        "choices": [{"message": {"tool_calls": [{"id": "1", "function": {"name": "x", "arguments": "{oops"}}]}}]}))
    o = OpenAIProvider("k", "m", "https://api.openai.com/v1", 5)
    assert (await o.generate([Message("user", "x")], [], 10, 0)).tool_calls[0].args == {"_invalid_json": True}
    respx.post("https://api.openai.com/v1/chat/completions").mock(return_value=httpx.Response(429))
    with pytest.raises(LLMUnavailable):
        await o.generate([Message("user", "x")], [], 10, 0)


# ---- privacy ---------------------------------------------------------------------------------------------------
def test_logging_redacts_tokens_and_phone_numbers():
    from app.logging_setup import redact
    text = redact("Bearer abc.def.ghi api_key=sk-123456789 call +91 98765 43210 or 9876543210")
    assert "abc.def" not in text and "sk-123456789" not in text and "98765" not in text.replace("[phone]", "")


async def test_message_text_is_not_logged_at_info(client, caplog):
    import logging
    with caplog.at_level(logging.INFO):
        await client.post("/v1/chat", json={"sessionId": "p", "farmId": 1, "message": "my secret farm note 12345"})
    assert "secret farm note" not in caplog.text


def test_xai_provider_uses_openai_wire_format_and_fails_fast():
    with pytest.raises(RuntimeError, match="XAI_API_KEY"):
        Settings(_env_file=None, llm_provider="xai").check()
    p = make_llm(Settings(_env_file=None, llm_provider="xai", xai_api_key="k", xai_model="m"))
    assert p.name == "xai" and str(p.inner.http.base_url).startswith("https://api.x.ai")


def test_groq_is_the_default_free_provider():
    with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
        Settings(_env_file=None, llm_provider="groq").check()
    with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
        Settings(_env_file=None, stt_provider="groq").check()
    s = Settings(_env_file=None, llm_provider="groq", stt_provider="groq", tts_provider="edge", groq_api_key="gsk_x")
    s.check()
    p = make_llm(s)
    assert p.name == "groq" and str(p.inner.http.base_url).startswith("https://api.groq.com/openai/v1")
    assert p.inner.model == "llama-3.3-70b-versatile"

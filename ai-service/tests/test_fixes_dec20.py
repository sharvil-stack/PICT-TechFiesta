"""Regressions for the bugs found while testing the integrated build (Spring-shaped data, LLM failures)."""
from __future__ import annotations

import httpx
import pytest

from app.agent import replies
from app.llm.base import LLMUnavailable, Message
from app.llm.openai_provider import OpenAIProvider


def zone(**over):
    base = {"zoneId": 1, "name": "Plot 1", "crop": "Tomato", "irrigationRequired": True, "priority": "HIGH",
            "runtimeMinutes": None, "plannedStart": None, "requiredWaterM3": 6.2, "adviceStatus": "IRRIGATE",
            "sensorHealth": "UNKNOWN"}
    return {**base, **over}


@pytest.mark.parametrize("lang", ["en", "hi", "mr"])
def test_plan_without_start_time_does_not_crash(lang):
    """The 500 in the screenshot: Spring gives no plannedStart/runtimeMinutes."""
    text = replies.render("get_today_plan", {"source": "live", "zones": [zone()]}, lang)
    assert "6200" in text


def test_plan_with_runtime_mentions_pump_time():
    text = replies.render("get_today_plan", {"zones": [zone(runtimeMinutes=160)]}, "en")
    assert "2 hours 40 minutes" in text and "6200" in text


def test_no_sensor_is_never_reported_as_no_need():
    text = replies.render("get_today_plan", {"zones": [zone(irrigationRequired=False, adviceStatus="SENSOR_UNAVAILABLE",
                                                            requiredWaterM3=0)]}, "en")
    assert "sensor" in text and "does not need" not in text


def test_many_plots_none_needing_water():
    zones = [zone(zoneId=i, irrigationRequired=False, adviceStatus="NOT_NEEDED", requiredWaterM3=0) for i in (1, 2)]
    assert replies.render("get_today_plan", {"zones": zones}, "en") == "No plot needs water right now."


def test_renderer_never_raises():
    assert replies.render("get_today_plan", {"zones": [{"oops": 1}]}, "en")  # falls back to a sentence


async def test_greeting_gets_a_friendly_reply(chat):
    r = await chat("hello", language="en")
    assert "water" in r["reply"].lower() and "agriculture office" not in r["reply"]


@pytest.mark.parametrize("code", ["SOIL_MOISTURE_LOW", "MOISTURE_ADEQUATE", "SENSOR_DATA_UNAVAILABLE",
                                  "ZONE_INACTIVE", "INVALID_CONFIGURATION", "CALCULATION_UNAVAILABLE"])
def test_spring_reason_codes_have_real_text(code):
    from app.i18n import units as u
    generic = u.reason("GENERIC", "en")
    for lang in ("en", "hi", "mr"):
        assert u.reason(code, lang, {"soilMoisturePct": 13.12}) != u.reason("GENERIC", lang)
    assert "13.1%" in u.reason("MOISTURE_ADEQUATE", "en", {"soilMoisturePct": 13.12}) and generic


async def _provider(handler, **kw):
    p = OpenAIProvider("k", "main", "http://llm", 5, **kw)
    p.http = httpx.AsyncClient(base_url="http://llm", transport=httpx.MockTransport(handler))
    return p


async def test_llm_error_reports_status_and_provider_message():
    def handler(req):
        return httpx.Response(400, json={"error": {"message": "Failed to call a function.", "code": "tool_use_failed"}})
    p = await _provider(handler)
    with pytest.raises(LLMUnavailable) as e:
        await p.generate([Message("user", "hi")], [], 50, 0.1)
    assert "HTTP 400" in str(e.value) and "Failed to call a function" in str(e.value) and "k" != str(e.value)


async def test_llm_bad_key_is_named_and_not_retried_on_other_model():
    calls = []

    def handler(req):
        calls.append(req.read())
        return httpx.Response(401, json={"error": {"message": "Invalid API Key"}})
    p = await _provider(handler, fallback_model="small")
    with pytest.raises(LLMUnavailable, match="401"):
        await p.generate([Message("user", "hi")], [], 50, 0.1)
    assert len(calls) == 1


async def test_llm_falls_back_to_second_model_when_first_is_retired():
    def handler(req):
        import json
        if json.loads(req.read())["model"] == "main":
            return httpx.Response(404, json={"error": {"message": "model decommissioned"}})
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})
    p = await _provider(handler, fallback_model="small")
    assert (await p.generate([Message("user", "hi")], [], 50, 0.1)).text == "ok"


async def test_insight_cards_in_mock_mode(client):
    r = await client.get("/v1/insights/zone", params={"farmId": 1, "zoneId": 1, "language": "en"})
    assert r.status_code == 200, r.text
    cards = r.json()["cards"]
    assert set(cards) == {"advice", "soil", "water", "sensor"}
    for c in cards.values():
        assert c["headline"] and c["tone"] in ("good", "watch", "act", "unknown")
        assert "{" not in c["headline"] + c["detail"]


async def test_insight_week(client):
    r = await client.get("/v1/insights/week", params={"farmId": 1, "language": "hi"})
    assert r.status_code == 200 and r.json()["card"]["metrics"]


async def test_diagnostics_in_mock_mode(client):
    r = await client.get("/v1/diagnostics")
    assert r.status_code == 200, r.text
    by_key = {c["key"]: c for c in r.json()["checks"]}
    assert by_key["models"]["status"] == "ok" and by_key["ml"]["status"] == "ok" and by_key["core"]["status"] == "ok"
    assert by_key["llm"]["status"] == "warn" and by_key["tts"]["status"] == "warn"


async def test_seed_history_then_forecast_works(client):
    r = await client.post("/v1/demo/seed-history", json={"farmId": 1, "zoneId": 2, "hours": 30})
    assert r.status_code == 200 and r.json()["saved"] > 150


async def test_ml_works_without_solar_radiation(client):
    """Spring has no radiation sensor; every live prediction used to fail with MODEL_NOT_READY."""
    from tests.test_ml import readings
    rows = [{k: v for k, v in r.items() if k not in ("radiationWm2", "radiation")} for r in readings()]
    r = await client.post("/v1/ml/soil-moisture/predict", json={"readings": rows, "irrigationEvents": [], "analogSector": 4})
    assert r.status_code == 200, r.text

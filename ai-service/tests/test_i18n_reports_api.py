from __future__ import annotations

import json
import re
import string

import httpx
import pytest
from pydantic import SecretStr

from app.i18n import units as u
from app.llm.base import LLMResponse
from app.llm.mock import MockLLM
from app.reports import templates

REQUIRED_CODES = ["MAD_REACHED_BEFORE_NEXT_WINDOW", "DEPLETION_BELOW_TRIGGER", "RAIN_POSTPONE",
                  "FORECAST_RAIN_TOO_UNCERTAIN", "MAX_POSTPONEMENTS_REACHED", "DEFICIT_OVERRIDE", "BUDGET_LIMITED",
                  "PRIORITISED_BY_CROP_STAGE", "SENSOR_SUSPECT", "SENSOR_FAILED_MODEL_ONLY", "WEATHER_STALE",
                  "POWER_WINDOW_LIMIT", "ZONE_RECENTLY_IRRIGATED", "OVERWET_STOP", "NO_FLOW_FAULT",
                  "VALVE_NOT_CONFIRMED"]


def fields(template: str) -> set[str]:
    return {f for _, f, _, _ in string.Formatter().parse(template) if f}


# ---- i18n ---------------------------------------------------------------------------------------
@pytest.mark.parametrize("code", REQUIRED_CODES)
def test_reason_has_all_languages_and_variables_resolve(code):
    table = u.load("reasons")
    assert set(table[code]) == {"en", "hi", "mr"}
    facts = {"forecastRainMm": 6, "rainProbabilityPct": 40}
    for lang in u.LANGS:
        text = u.reason(code, lang, facts)
        assert text and "{" not in text
        assert fields(table[code][lang]) == fields(table[code]["en"])  # same variables in every language


def test_devanagari_text_in_hi_mr():
    for code in REQUIRED_CODES:
        for lang in ("hi", "mr"):
            assert re.search(r"[\u0900-\u097f]", u.load("reasons")[code][lang])


def test_unknown_code_and_missing_facts_fall_back(caplog):
    assert u.reason("SOMETHING_NEW", "en") == u.load("reasons")["GENERIC"]["en"] and "unknown reason code" in caplog.text
    assert u.reason("FORECAST_RAIN_TOO_UNCERTAIN", "mr", {}) == u.load("reasons")["GENERIC"]["mr"]


def test_spec_examples_are_verbatim():
    assert u.reason("FORECAST_RAIN_TOO_UNCERTAIN", "en", {"forecastRainMm": 6, "rainProbabilityPct": 40}) == (
        "Rain is forecast (6 mm, 40% chance), but that is too small and uncertain to skip watering.")
    assert u.reason("MAD_REACHED_BEFORE_NEXT_WINDOW", "mr") == "पुढच्या वीज-वेळेआधी जमिनीतील पाणी कमी पडेल, म्हणून आज रात्री पाणी द्या."


def test_messages_complete_and_placeholders_match():
    for key, langs in u.load("messages").items():
        assert set(langs) == {"en", "hi", "mr"}, key
        assert fields(langs["hi"]) == fields(langs["en"]) == fields(langs["mr"]), key


def test_unit_helpers():
    assert u.duration(267, "en") == "4 hours 27 minutes" and u.duration(60, "en") == "1 hour"
    assert u.duration(30, "mr") == "30 मिनिटे" and u.duration(125, "hi") == "2 घंटे 5 मिनट"
    assert u.clock("2026-12-17T22:00:00+05:30", "en") == "10 pm"
    assert u.clock("2026-12-17T22:00:00+05:30", "mr") == "रात्री 10 वाजता"
    assert u.clock("2026-12-17T06:30:00+05:30", "hi") == "सुबह 6:30 बजे"
    assert u.num(53.0) == "53" and u.num(53.3) == "53.3"


async def test_explain_endpoint_uses_templates_without_llm(client):
    r = (await client.post("/v1/explain/recommendation", json={"farmId": 1, "zoneId": 1, "language": "hi"})).json()
    assert r["reasonCodes"] == ["MAD_REACHED_BEFORE_NEXT_WINDOW", "FORECAST_RAIN_TOO_UNCERTAIN"]
    assert "6 मिमी, 40% संभावना" in r["text"] and r["dataProvenance"] == "synthetic"
    bad = await client.post("/v1/explain/recommendation", json={"farmId": 1, "zoneId": 99, "language": "en"})
    assert bad.status_code == 404


async def test_explain_via_chat_gives_rain_reason_and_nothing_invented(chat):
    r = await chat("क्यों? बारिश नहीं होगी क्या?")
    assert r["language"] == "hi" and "6 मिमी" in r["reply"]
    facts = r["facts"][0]["data"]
    assert facts["reasonCodes"] == ["MAD_REACHED_BEFORE_NEXT_WINDOW", "FORECAST_RAIN_TOO_UNCERTAIN"]


# ---- weekly report ------------------------------------------------------------------------------------
async def test_weekly_template_report(client, farm):
    r = (await client.post("/v1/reports/weekly", json={"farmId": 1, "language": "en"})).json()
    assert r["generatedBy"] == "template" and "214.5 cubic metres" in r["narrative"] and "demo data" in r["narrative"]
    assert 3 <= len(r["recommendations"]) <= 5 and r["validation"] == {"grounded": True, "warnings": []}
    assert any(f["name"] == "waterUsedM3" for f in r["factsUsed"]) and r["dataProvenance"] == "synthetic"
    assert "sav" not in r["narrative"].lower()


@pytest.mark.parametrize("lang,word", [("mr", "घनमीटर"), ("hi", "घनमीटर"), ("en", "cubic")])
async def test_weekly_languages(client, lang, word):
    r = (await client.post("/v1/reports/weekly", json={"farmId": 1, "language": lang, "weekStart": "2026-12-10"})).json()
    assert word in r["narrative"] and "10" in r["narrative"]


GOOD = {"narrative": "This week 214.5 cubic metres of water were used. This is based on demo data.",
        "recommendations": ["Check drip lines for leaks.", "Look at the plan every evening.", "Report rain on your field."]}


async def report_with(make_app, payload):
    app = make_app(llm=MockLLM([LLMResponse(text=payload if isinstance(payload, str) else json.dumps(payload))]))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://ai") as c:
        return (await c.post("/v1/reports/weekly", json={"farmId": 1, "language": "en"})).json()


async def test_llm_report_accepted_when_grounded(make_app):
    r = await report_with(make_app, GOOD)
    assert r["generatedBy"] == "llm" and r["narrative"] == GOOD["narrative"] and r["validation"]["warnings"] == []


@pytest.mark.parametrize("bad,why", [
    ({**GOOD, "narrative": "This week 300 cubic metres of water were used."}, "number"),
    ({**GOOD, "recommendations": ["You saved 20% of water."] * 3}, "savings"),
    ({**GOOD, "narrative": "You saved a lot of water this week."}, "savings"),
    ({**GOOD, "recommendations": ["Only one."]}, "3 to 5"),
    ("not json at all", "unreadable"),
])
async def test_llm_report_failures_fall_back_to_template(make_app, bad, why):
    r = await report_with(make_app, bad)
    assert r["generatedBy"] == "template" and r["validation"]["warnings"]
    assert "214.5 cubic metres" in r["narrative"]


async def test_llm_down_report_still_works(make_app):
    class Down(MockLLM):
        async def generate(self, *a, **k):
            from app.llm.base import LLMUnavailable
            raise LLMUnavailable("x")
    app = make_app(llm=Down())
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://ai") as c:
        r = (await c.post("/v1/reports/weekly", json={"farmId": 1, "language": "mr"})).json()
    assert r["generatedBy"] == "template" and "LLM unavailable" in r["validation"]["warnings"][0]


def test_report_templates_mention_sensor_and_stress():
    stats = {"weekStart": "2026-12-10", "waterUsedM3": 10, "rainMm": 0, "irrigationEvents": 1, "alerts": 1,
             "sensorIncidents": 1, "zones": [{"name": "Onion plot", "stressDays": 2}], "dataProvenance": "synthetic"}
    _, advice = templates.build(stats, "en")
    assert "sensor" in advice[0] and "Onion plot" in advice[1] and 3 <= len(advice) <= 5


async def test_chat_weekly_report_marathi(chat):
    r = await chat("या आठवड्याचा रिपोर्ट सांगा.")
    assert r["language"] == "mr" and "घनमीटर" in r["reply"] and "डेमो" in r["reply"]


# ---- API shell ---------------------------------------------------------------------------------------------
async def test_health_ready_and_demo(client):
    assert (await client.get("/health")).json() == {"status": "ok"}
    ready = (await client.get("/ready")).json()
    assert ready["ready"] and ready["models"] == {"soil_moisture": True, "water_demand": True, "sensor_anomaly": True}
    assert ready["providers"] == {"llm": "mock", "stt": "mock", "tts": "mock"}
    assert "key" not in json.dumps(ready).lower().replace("keyboard", "")
    page = await client.get("/demo")
    assert page.status_code == 200 and "text/html" in page.headers["content-type"] and "MediaRecorder" in page.text


async def test_demo_zone_status_card(client):
    z = (await client.get("/v1/demo/zone-status", params={"zoneId": 1})).json()
    assert z["execution"]["state"] == "RECOMMENDED"
    assert (await client.get("/v1/demo/zone-status", params={"zoneId": 99})).status_code == 404
    assert len((await client.get("/v1/demo/zones")).json()["zones"]) == 3


async def test_error_shape_and_request_id(client):
    r = await client.post("/v1/chat", json={"farmId": 1}, headers={"X-Request-ID": "abc-123"})
    body = r.json()
    assert r.status_code == 422 and set(body) == {"code", "message", "requestId", "details"}
    assert body["code"] == "VALIDATION_ERROR" and body["requestId"] == "abc-123" == r.headers["X-Request-ID"]
    assert (await client.get("/nope")).json()["code"] == "NOT_FOUND"
    assert client.app.state.services.settings.app_env == "dev"  # type: ignore[attr-defined]
    ok = await client.get("/health")
    assert len(ok.headers["X-Request-ID"]) >= 16


async def test_core_unavailable_error_code(make_app):
    from app.config import Settings
    from app.main import create_app

    def down(request):
        raise httpx.ConnectError("x")
    app = create_app(Settings(_env_file=None), core_transport=httpx.MockTransport(down))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://ai") as c:
        r = await c.post("/v1/explain/recommendation", json={"farmId": 1, "zoneId": 1, "language": "en"})
        assert r.status_code == 503 and r.json()["code"] == "CORE_UNAVAILABLE"
        assert (await c.get("/ready")).json()["ready"] is False
        assert (await c.get("/health")).status_code == 200


async def test_api_key_protects_v1_only(make_app):
    app = make_app(ai_service_api_key=SecretStr("s3cret"))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://ai") as c:
        assert (await c.get("/health")).status_code == 200 and (await c.get("/demo")).status_code == 200
        r = await c.get("/v1/ml/models")
        assert r.status_code == 401 and r.json()["code"] == "UNAUTHORIZED"
        assert (await c.get("/v1/ml/models", headers={"X-API-Key": "wrong"})).status_code == 401
        assert (await c.get("/v1/ml/models", headers={"X-API-Key": "s3cret"})).status_code == 200


async def test_cors_headers(client):
    r = await client.options("/v1/chat", headers={"Origin": "http://localhost:5173",
                                                  "Access-Control-Request-Method": "POST"})
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"


async def test_long_message_is_capped_and_bad_session_ids_rejected(client):
    ok = await client.post("/v1/chat", json={"sessionId": "s", "farmId": 1, "message": "water " * 600})
    assert ok.status_code == 200
    bad = await client.post("/v1/chat", json={"sessionId": "../../etc", "farmId": 1, "message": "hi"})
    assert bad.status_code == 422
    assert (await client.post("/v1/chat", json={"sessionId": "s", "farmId": 1, "message": "x" * 4001})).status_code == 422

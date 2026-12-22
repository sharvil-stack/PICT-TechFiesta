from __future__ import annotations

import asyncio

import pytest

from app.agent import intents


@pytest.mark.parametrize("text", ["stop", "Stop!", "STOP PUMP", "stop the pump", "please stop", "band karo",
                                  "बंद करो", "पंप बंद करो", "बंद करा", "थांबवा", "पंप थांबवा।", "रोको"])
def test_stop_phrases(text):
    assert intents.is_stop(text)


@pytest.mark.parametrize("text", ["don't stop", "Do not stop the pump", "when will it stop?", "stop?",
                                  "should I stop the pump", "बंद मत करो", "बंद कब होगा?", "थांबवू नका",
                                  "stop sign", "unstoppable", "pump status", "start", ""])
def test_not_stop_phrases(text):
    assert not intents.is_stop(text)


@pytest.mark.parametrize("text,expected", [("yes", True), ("होय", True), ("हाँ", True), ("हो", True),
                                           ("no", False), ("नाही", False), ("नहीं", False), ("maybe", None),
                                           ("yes but later", None)])
def test_yes_no(text, expected):
    assert intents.yes_no(text) is expected


async def test_stop_runs_immediately_without_confirmation(chat, farm, clock):
    await chat("Start the onion zone for 30 minutes.")
    await chat("yes")
    r = await chat("stop")
    assert [t["tool"] for t in r["toolTrace"]] == ["stop_irrigation"] and r["pendingAction"] is None
    clock.advance(seconds=1)
    assert farm.execution(2)["state"] == "ABORTED"


async def test_dont_stop_never_stops(chat, farm):
    await chat("Start the onion zone for 30 minutes.")
    await chat("yes")
    for text in ("Don't stop", "when will it stop?", "बंद मत करो"):
        r = await chat(text)
        assert "stop_irrigation" not in [t["tool"] for t in r["toolTrace"]]
    assert farm.execution(2)["state"] in ("COMMANDED", "VALVE_CONFIRMED", "RUNNING")


async def test_stop_stops_every_zone_even_with_a_selected_zone(chat, farm):
    r = await chat("stop", zoneId=3)
    assert len(r["facts"][0]["data"]["stopped"]) == 3


async def test_stop_in_hindi_and_marathi(chat):
    for text, lang in (("बंद करो", "hi"), ("थांबवा", "mr")):
        r = await chat(text, language=lang)
        assert r["language"] == lang and "stop_irrigation" in [t["tool"] for t in r["toolTrace"]]


async def test_stop_failure_tells_farmer_to_switch_off_by_hand(make_app, mock_app):
    import httpx

    def down(request):
        raise httpx.ConnectError("down")
    from app.config import Settings
    from app.main import create_app
    app = create_app(Settings(_env_file=None), core_transport=httpx.MockTransport(down))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://ai") as c:
        r = (await c.post("/v1/chat", json={"sessionId": "x", "farmId": 1, "message": "stop", "language": "en"})).json()
    assert "by hand" in r["reply"] and r["degraded"] is True


async def test_stop_is_not_blocked_by_a_busy_session(client):
    agent = client.app.state.services.agent  # type: ignore[attr-defined]
    from app.agent.sessions import session_key
    lock = agent._lock(session_key("busy", 1, None))
    async with lock:  # another turn is "in flight"
        r = await asyncio.wait_for(client.post("/v1/chat", json={
            "sessionId": "busy", "farmId": 1, "message": "stop"}), 5)
    assert r.status_code == 200 and "stop_irrigation" in [t["tool"] for t in r.json()["toolTrace"]]


async def test_stop_voids_an_earlier_proposal(chat):
    r = await chat("Start the onion zone for 30 minutes.")
    assert r["pendingAction"]
    await chat("stop")
    assert (await chat("yes", language="en"))["reply"].startswith("There is nothing")


@pytest.mark.parametrize("text,tool", [
    ("Do I need to water the cane tonight?", "get_today_plan"),
    ("आज रात्री उसाला पाणी द्यायचं का?", "get_today_plan"),
    ("क्यों? बारिश नहीं होगी क्या?", "explain_recommendation"),
    ("मला ११ वाजता जमणार नाही.", "propose_swap_turn"),
    ("What if the borewell water drops by half?", "run_what_if"),
    ("आज दोपहर में करीब 10 मिमी बारिश हुई थी।", "report_rain"),
    ("Start the onion zone for 30 minutes.", "propose_start_irrigation"),
    ("पंप चालू आहे का? किती पाणी दिलं?", "get_zone_status"),
    ("Is sensor 1 working?", "get_alerts"),
    ("या आठवड्याचा रिपोर्ट सांगा.", "get_weekly_report"),
])
def test_offline_router_acceptance_phrases(text, tool):
    assert intents.route(text)[0][0] == tool


def test_router_arguments_and_out_of_scope():
    assert intents.route("Start the onion zone for 30 minutes.")[0][1] == {"zone": "onion", "durationMinutes": 30.0}
    assert intents.route("What if water drops by half?")[0][1] == {"budgetPercent": 50}
    assert intents.route("आज दोपहर में करीब १० मिमी बारिश हुई थी।")[0][1] == {"rainMm": 10.0}
    assert intents.route("Can you give me a loan?") == []
    assert intents.route("which pesticide should I spray?") == []


def test_regressions_found_by_evals():
    assert intents.route("Why should I irrigate the cane? Won't it rain?")[0][0] == "explain_recommendation"
    assert intents.route("का? पाऊस पडणार नाही का?")[0][0] == "explain_recommendation"
    assert intents.route("I won't be able to do 11 pm")[0][0] == "propose_swap_turn"

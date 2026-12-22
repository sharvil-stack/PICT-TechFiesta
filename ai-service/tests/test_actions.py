from __future__ import annotations

import time

import pytest


async def test_start_confirm_flow_sends_token_and_runs(chat, client, farm, clock):
    r = await chat("Start the onion zone for 30 minutes.")
    p = r["pendingAction"]
    assert p["type"] == "start" and "30 minutes" in p["summary"] and farm.runs == {}
    done = (await client.post("/v1/chat/confirm", json={"sessionId": "s1", "actionId": p["actionId"],
                                                        "decision": "confirm"})).json()
    assert done["status"] == "executed" and "Water is not confirmed yet" in done["reply"]
    assert 2 in farm.runs  # the mock core refuses START without a confirmationToken


async def test_cancel_never_executes(chat, client, farm):
    p = (await chat("Start the onion zone for 30 minutes."))["pendingAction"]
    r = (await client.post("/v1/chat/confirm", json={"sessionId": "s1", "actionId": p["actionId"],
                                                     "decision": "cancel"})).json()
    assert r["status"] == "cancelled" and farm.runs == {}
    assert (await chat("yes", language="en"))["reply"].startswith("There is nothing")


async def test_expired_action_is_never_executed(chat, client, farm):
    p = (await chat("Start the onion zone for 30 minutes."))["pendingAction"]
    agent = client.app.state.services.agent  # type: ignore[attr-defined]
    key = agent.store.keys_for("s1")[0]
    session = agent.store.get(key)
    session.pending.expiresAt = time.time() - 1
    agent.store.save(session)
    r = await client.post("/v1/chat/confirm", json={"sessionId": "s1", "actionId": p["actionId"],
                                                    "decision": "confirm"})
    assert r.status_code == 200 and r.json()["status"] == "expired" and farm.runs == {}
    again = await client.post("/v1/chat/confirm", json={"sessionId": "s1", "actionId": p["actionId"],
                                                        "decision": "confirm"})
    assert again.status_code == 409 and again.json()["code"] == "ACTION_EXPIRED"


async def test_expired_action_by_typing_yes(chat, client, farm):
    await chat("Start the onion zone for 30 minutes.")
    agent = client.app.state.services.agent  # type: ignore[attr-defined]
    key = agent.store.keys_for("s1")[0]
    session = agent.store.get(key)
    session.pending.expiresAt = time.time() - 1
    agent.store.save(session)
    r = await chat("yes", language="en")
    assert "expired" in r["reply"] and farm.runs == {}


async def test_action_cannot_run_twice(chat, client, farm):
    p = (await chat("Start the onion zone for 30 minutes."))["pendingAction"]
    body = {"sessionId": "s1", "actionId": p["actionId"], "decision": "confirm"}
    assert (await client.post("/v1/chat/confirm", json=body)).status_code == 200
    assert (await client.post("/v1/chat/confirm", json=body)).status_code == 409


async def test_wrong_action_id_and_other_session_cannot_confirm(chat, client, farm):
    p = (await chat("Start the onion zone for 30 minutes.", session="alice"))["pendingAction"]
    bad = await client.post("/v1/chat/confirm", json={"sessionId": "alice", "actionId": "nope", "decision": "confirm"})
    assert bad.status_code == 409
    other = await client.post("/v1/chat/confirm", json={"sessionId": "mallory", "actionId": p["actionId"],
                                                        "decision": "confirm"})
    assert other.status_code == 409 and farm.runs == {}


async def test_core_rejection_tells_the_real_reason_and_never_retries(chat, client, farm):
    farm.reject_reason = "OUTSIDE_POWER_WINDOW"
    await chat("Start the onion zone for 30 minutes.", language="en")
    r = await chat("yes", language="en")
    assert "It was not done" in r["reply"] and "no pump power at this time" in r["reply"]
    assert farm.runs == {} and (await chat("yes"))["reply"].startswith("There is nothing")
    for code, text in (("SAFETY_INTERLOCK", "safety rule"), ("PUMP_BUSY", "Another plot")):
        farm.reject_reason = code
        await chat("Start the onion zone for 30 minutes.", language="en")
        assert text in (await chat("yes", language="en"))["reply"]


async def test_core_rejection_in_marathi(chat, farm):
    farm.reject_reason = "OUTSIDE_POWER_WINDOW"
    await chat("Start the onion zone for 30 minutes.", language="mr")
    r = await chat("होय", language="mr")
    assert "ते झाले नाही" in r["reply"] and "वीज नाही" in r["reply"]


async def test_swap_flow_marathi_acceptance(chat, farm):
    r = await chat("मला ११ वाजता जमणार नाही.")
    assert r["pendingAction"]["type"] == "swap" and "हो किंवा नाही" in r["reply"]
    done = await chat("होय")
    assert "झाले" in done["reply"] and farm.turn_start[1].hour == 0


async def test_yes_after_unrelated_turn_rereads_proposal_first(chat, farm):
    await chat("Start the onion zone for 30 minutes.", language="en")
    await chat("what is the water budget?", language="en")
    r = await chat("yes", language="en")
    assert "Start Onion plot for 30 minutes" in r["reply"] and farm.runs == {}
    assert "Command sent" in (await chat("yes", language="en"))["reply"] and 2 in farm.runs


async def test_new_proposal_replaces_the_old_one(chat, client, farm):
    a = (await chat("Start the onion zone for 30 minutes."))["pendingAction"]
    b = (await chat("Start the tomato zone for 10 minutes."))["pendingAction"]
    assert a["actionId"] != b["actionId"]
    stale = await client.post("/v1/chat/confirm", json={"sessionId": "s1", "actionId": a["actionId"], "decision": "confirm"})
    assert stale.status_code == 409


async def test_rain_report_reads_amount_back_without_confirmation(chat, farm):
    before = farm.zones[1]["depletionMm"]
    r = await chat("आज दोपहर में करीब 10 मिमी बारिश हुई थी।")
    assert r["pendingAction"] is None and "10" in r["reply"] and farm.zones[1]["depletionMm"] == before - 10


async def test_what_if_names_priority_zone_and_unmet(chat):
    r = await chat("What if the borewell water drops by half?")
    assert "Onion plot gets water first" in r["reply"] and "33.3 cubic metres" in r["reply"]
    assert "most sensitive growth stage" in r["reply"]


@pytest.mark.parametrize("path", ["/v1/chat/confirm"])
async def test_confirm_validation(client, path):
    r = await client.post(path, json={"sessionId": "s", "actionId": "a", "decision": "maybe"})
    assert r.status_code == 422 and r.json()["code"] == "VALIDATION_ERROR"

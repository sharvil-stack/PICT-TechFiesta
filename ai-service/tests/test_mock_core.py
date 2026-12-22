from __future__ import annotations

import httpx
import pytest

TOKEN = "t-1"


@pytest.fixture
async def core(mock_app):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=mock_app), base_url="http://core") as c:
        yield c


async def test_start_lifecycle_and_never_delivered_early(core, clock):
    assert (await core.post("/api/irrigation/commands", json={
        "zoneId": 2, "action": "START", "durationMinutes": 30, "confirmationToken": TOKEN})).status_code == 200
    states = []
    for seconds in (0, 0.1, 0.2, 5, 600):  # real seconds; the mock warps time x60
        clock.advance(seconds=seconds)
        e = (await core.get("/api/zones/2/status")).json()["execution"]
        states.append((e["state"], e["deliveredVolumeL"]))
    assert [s for s, _ in states][0] == "COMMANDED" and states[0][1] == 0
    assert [s for s, _ in states][-1] == "COMPLETED" and states[-1][1] == 30 * 222
    assert "RUNNING" in [s for s, _ in states] or "VALVE_CONFIRMED" in [s for s, _ in states]


async def test_valve_failure_is_faulted_with_zero_volume(core, clock, farm):
    await core.post("/mock/valve-fail/2")
    await core.post("/api/irrigation/commands", json={
        "zoneId": 2, "action": "START", "durationMinutes": 30, "confirmationToken": TOKEN})
    clock.advance(seconds=1)
    e = (await core.get("/api/zones/2/status")).json()["execution"]
    assert e["state"] == "FAULTED" and e["fault"] == "VALVE_NOT_CONFIRMED" and e["deliveredVolumeL"] == 0
    alerts = (await core.get("/api/alerts/1")).json()["alerts"]
    assert any(a["type"] == "VALVE_NOT_CONFIRMED" for a in alerts)


async def test_start_needs_token_and_stop_does_not(core):
    r = await core.post("/api/irrigation/commands", json={"zoneId": 2, "action": "START", "durationMinutes": 5})
    assert r.status_code == 409 and r.json()["reasonCodes"] == ["CONFIRMATION_REQUIRED"]
    assert (await core.post("/api/irrigation/commands", json={"zoneId": 2, "action": "STOP"})).status_code == 200


async def test_reject_flag_and_busy_pump(core):
    await core.post("/mock/reject-commands", params={"reason": "OUTSIDE_POWER_WINDOW"})
    r = await core.post("/api/irrigation/commands", json={
        "zoneId": 2, "action": "START", "durationMinutes": 5, "confirmationToken": TOKEN})
    assert r.status_code == 409 and r.json()["reasonCodes"] == ["OUTSIDE_POWER_WINDOW"]
    await core.post("/mock/reset")
    body = {"action": "START", "durationMinutes": 60, "confirmationToken": TOKEN}
    assert (await core.post("/api/irrigation/commands", json={"zoneId": 1, **body})).status_code == 200
    busy = await core.post("/api/irrigation/commands", json={"zoneId": 2, **body})
    assert busy.json()["reasonCodes"] == ["PUMP_BUSY"]


async def test_whatif_matches_contract_example(core):
    r = (await core.post("/api/water/whatif", json={"farmId": 1, "budgetPercent": 50, "horizonDays": 3})).json()
    assert r["result"]["waterUsedM3"] == 60.0 and r["result"]["unmetM3"] == 33.3
    assert r["result"]["zones"][0]["name"] == "Onion plot" and r["reasonCodes"] == ["PRIORITISED_BY_CROP_STAGE"]
    full = (await core.post("/api/water/whatif", json={"farmId": 1, "budgetPercent": 100})).json()
    assert full["result"]["unmetM3"] == 0 and full["reasonCodes"] == []


async def test_rain_changes_depletion_and_validates(core):
    before = (await core.get("/api/zones/1/status")).json()["depletionMm"]
    await core.post("/api/weather/rain-report", json={"farmId": 1, "rainMm": 10, "source": "farmer"})
    assert (await core.get("/api/zones/1/status")).json()["depletionMm"] == before - 10
    bad = await core.post("/api/weather/rain-report", json={"farmId": 1, "rainMm": 9999, "source": "farmer"})
    assert bad.status_code == 422


async def test_swap_returns_two_alternatives_and_confirm(core):
    r = (await core.post("/api/irrigation/turns/swap-request", json={"zoneId": 1, "confirmationToken": TOKEN})).json()
    assert len(r["alternatives"]) == 2
    alt = r["alternatives"][0]
    ok = await core.post("/api/irrigation/turns/swap-confirm", json={
        "zoneId": 1, "alternativeId": alt["alternativeId"], "confirmationToken": TOKEN})
    assert ok.status_code == 200
    assert (await core.get("/api/irrigation/plan/1")).json()["turns"][0]["start"] == alt["start"]
    gone = await core.post("/api/irrigation/turns/swap-confirm", json={
        "zoneId": 1, "alternativeId": "nope", "confirmationToken": TOKEN})
    assert gone.status_code == 409


async def test_sensor_suspect_and_ingest(core):
    await core.post("/mock/sensor-suspect/1")
    rec = (await core.get("/api/irrigation/recommendations/1")).json()["zones"][0]
    assert rec["sensorHealth"]["overall"] == "SUSPECT" and "SENSOR_SUSPECT" in rec["reasonCodes"]
    await core.post("/api/sensors/readings", json={"zoneId": 1, "readings": [{"ts": "x", "soilMoisturePct": 1}]})
    assert (await core.get("/api/sensors/1/readings", params={"hours": 1})).json()["readings"][-1]["ts"] == "x"


async def test_unknown_farm_and_zone_are_404(core):
    assert (await core.get("/api/farms/9")).status_code == 404
    assert (await core.get("/api/zones/9/status")).status_code == 404

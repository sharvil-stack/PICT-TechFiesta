from __future__ import annotations


async def test_simulate_shows_fault_verdicts(client):
    r = (await client.get("/v1/demo/simulate", params={"days": 2, "faults": "flatline:2:30:18"})).json()
    by_zone = {z["zoneId"]: z for z in r["zones"]}
    assert by_zone[2]["faultCounts"]["flatline"] > 100 and by_zone[2]["verdict"]["label"] == "SUSPECT"
    assert by_zone[1]["verdict"]["label"] == "OK" and len(by_zone[1]["series"]) == 288


async def test_simulate_validation_and_dev_only(client):
    assert (await client.get("/v1/demo/simulate", params={"faults": "nonsense"})).status_code == 422
    client.app.state.services.settings.app_env = "prod"  # type: ignore[attr-defined]
    assert (await client.get("/v1/demo/simulate")).status_code == 404


async def test_simulate_send_reaches_core(client, farm):
    assert (await client.post("/v1/demo/simulate/send", params={"days": 1})).json() == {"sent": 432}
    assert len(farm.ingested[1]) == 144


async def test_overview_and_whatif_for_the_ui(client):
    o = (await client.get("/v1/demo/overview")).json()
    assert len(o["zones"]) == 3 and o["zones"][0]["recommendation"]["irrigationRequired"] and o["budget"]["availableM3"] == 120
    w = (await client.post("/v1/demo/whatif", json={"budgetPercent": 50, "language": "mr"})).json()
    assert w["result"]["unmetM3"] == 33.3 and "सर्वात नाजूक" in w["reasons"][0]
    assert (await client.post("/v1/demo/whatif", json={"budgetPercent": 150})).status_code == 422

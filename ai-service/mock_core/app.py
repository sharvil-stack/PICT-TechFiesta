"""Mock Spring Boot core (port 8080) implementing contract v0 with dynamic behaviour."""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core import endpoints as ep
from mock_core.state import PROVENANCE, Rejected, State


def create_app(state: State | None = None) -> FastAPI:
    st = state or State()
    api = FastAPI(title="Paali mock core", version="0.1")
    api.state.farm = st

    @api.exception_handler(Rejected)
    async def rejected(_: Request, e: Rejected) -> JSONResponse:
        return JSONResponse({"code": e.reason, "message": e.message, "reasonCodes": [e.reason]}, e.status)

    def check_farm(farm_id: int) -> None:
        if farm_id != 1:
            raise Rejected("Farm not found", "FARM_NOT_FOUND", 404)

    def recommendation(z: dict[str, Any]) -> dict[str, Any]:
        zid, req = z["zoneId"], z["required"]
        rain = {"forecastRainMm": 6, "rainProbabilityPct": 40, "etcMmPerDay": 5.98}
        reasons = (["MAD_REACHED_BEFORE_NEXT_WINDOW", "FORECAST_RAIN_TOO_UNCERTAIN"]
                   if req else ["DEPLETION_BELOW_TRIGGER"])
        if zid in st.suspect:
            reasons.append("SENSOR_SUSPECT")
        return {"zoneId": zid, "name": z["name"], "crop": z["crop"], "stage": z["stage"],
                "areaHa": z["areaHa"], "irrigationRequired": req,
                "urgency": "TODAY" if req else "NONE", "priority": z["priority"],
                "depletionMm": z["depletionMm"], "tawMm": z["tawMm"],
                "requiredWaterM3": z["m3"], "runtimeMinutes": z["minutes"],
                "plannedStart": st.next_start(zid).isoformat() if req else None,
                "reasonCodes": reasons, "explanationFacts": rain,
                "confidence": "MEDIUM" if zid in st.suspect else "HIGH",
                "sensorHealth": {"overall": st.sensor_status(zid), "sensors": [
                    {"sensorId": f"S{zid}", "depthCm": 15, "status": st.sensor_status(zid)}]},
                "executionState": st.execution(zid)["state"], "dataProvenance": PROVENANCE}

    @api.get("/")
    def root() -> dict[str, str]:
        return {"service": "paali-mock-core"}

    @api.get(ep.FARM)
    def farm(farmId: int) -> dict[str, Any]:
        check_farm(farmId)
        return {"farmId": 1, "name": "Demo farm", "language": "mr", "waterSource": "borewell",
                "powerWindows": [{"start": "22:00", "end": "06:00"}], "dataProvenance": PROVENANCE}

    @api.get(ep.ZONES)
    def zones(farmId: int) -> dict[str, Any]:
        check_farm(farmId)
        return {"farmId": farmId, "zones": [
            {k: z[k] for k in ("zoneId", "name", "crop", "stage", "areaHa")} for z in st.zones.values()]}

    @api.get(ep.ZONE_STATUS)
    def status(zoneId: int) -> dict[str, Any]:
        z = st.zone(zoneId)
        return {"zoneId": zoneId, "name": z["name"], "crop": z["crop"], "stage": z["stage"],
                "soilLayers": [
                    {"depthCm": "0-30", "usableWaterPct": 74, "sensorStatus": st.sensor_status(zoneId)},
                    {"depthCm": "30-60", "usableWaterPct": 81, "sensorStatus": "OK"}],
                "depletionMm": z["depletionMm"], "tawMm": z["tawMm"], "execution": st.execution(zoneId),
                "lastUpdated": st.now().isoformat(timespec="seconds"), "dataProvenance": PROVENANCE}

    @api.get(ep.RECOMMENDATIONS)
    def recs(farmId: int) -> dict[str, Any]:
        check_farm(farmId)
        return {"farmId": 1, "generatedAt": st.now().isoformat(timespec="seconds"),
                "zones": [recommendation(z) for z in st.zones.values()]}

    @api.get(ep.PLAN)
    def plan(farmId: int, days: int = 3) -> dict[str, Any]:
        check_farm(farmId)
        return {"farmId": 1, "days": days, "turns": [
            {"zoneId": z["zoneId"], "start": st.next_start(z["zoneId"]).isoformat(),
             "durationMinutes": z["minutes"]} for z in st.zones.values() if z["required"]],
            "dataProvenance": PROVENANCE}

    @api.get(ep.EXPLAIN)
    def explain(zoneId: int) -> dict[str, Any]:
        r = recommendation(st.zone(zoneId))
        return {"zoneId": zoneId, "name": r["name"], "reasonCodes": r["reasonCodes"],
                "explanationFacts": r["explanationFacts"], "dataProvenance": PROVENANCE}

    @api.get(ep.BUDGET)
    def budget(farmId: int) -> dict[str, Any]:
        check_farm(farmId)
        return {"farmId": 1, "availableM3": st.budget_m3, "usedM3": st.used_m3,
                "dataProvenance": PROVENANCE}

    @api.post(ep.WHATIF)
    def whatif(body: dict[str, Any]) -> dict[str, Any]:
        check_farm(body.get("farmId", 0))
        return st.whatif(float(body["budgetPercent"]))

    @api.post(ep.SWAP_REQUEST)
    def swap(body: dict[str, Any]) -> dict[str, Any]:
        z = st.zone(body["zoneId"])
        return {"zoneId": z["zoneId"], "name": z["name"], "alternatives": st.swap_options(z["zoneId"])}

    @api.post(ep.SWAP_CONFIRM)
    def swap_confirm(body: dict[str, Any]) -> dict[str, Any]:
        alt = st.swaps.get(body.get("alternativeId", ""))
        if not alt or not body.get("confirmationToken"):
            raise Rejected("That slot is no longer available.", "SLOT_UNAVAILABLE")
        from datetime import datetime
        st.turn_start[alt["zoneId"]] = datetime.fromisoformat(alt["start"])
        return {"accepted": True, "start": alt["start"]}

    @api.post(ep.RAIN_REPORT)
    def rain(body: dict[str, Any]) -> dict[str, Any]:
        check_farm(body.get("farmId", 0))
        mm = float(body["rainMm"])
        if not 0 <= mm <= 500:
            raise Rejected("Rain amount is not plausible.", "INVALID_RAIN", 422)
        st.rain_mm += mm
        for z in st.zones.values():
            if body.get("zoneId") in (None, z["zoneId"]):
                z["depletionMm"] = round(max(0.0, z["depletionMm"] - mm), 1)
        return {"accepted": True, "rainMm": mm}

    @api.get(ep.ALERTS)
    def alerts(farmId: int) -> dict[str, Any]:
        check_farm(farmId)
        items = [{"alertId": f"sensor-{z}", "zoneId": z, "type": "SENSOR_SUSPECT", "severity": "WARNING",
                  "message": f"Sensor S{z} readings look unusual."} for z in sorted(st.suspect)]
        items += [{"alertId": f"valve-{z}", "zoneId": z, "type": "VALVE_NOT_CONFIRMED",
                   "severity": "CRITICAL", "message": "Valve did not confirm."}
                  for z in st.runs if st.execution(z)["state"] == "FAULTED"]
        return {"farmId": 1, "alerts": items + st.extra_alerts}

    @api.get(ep.HISTORY)
    def history(zoneId: int, days: int = 7) -> dict[str, Any]:
        return {"zoneId": zoneId, "events": st.events(zoneId, min(days, 60)), "dataProvenance": PROVENANCE}

    @api.post(ep.COMMANDS)
    def command(body: dict[str, Any]) -> dict[str, Any]:
        action = body.get("action")
        if action not in ("START", "STOP"):
            raise Rejected("Unknown action.", "INVALID_ACTION", 422)
        state_ = st.command(body["zoneId"], action, body.get("durationMinutes"), body.get("confirmationToken"))
        return {"zoneId": body["zoneId"], "state": state_}

    @api.get(ep.WEEKLY_STATS)
    def weekly(farmId: int, weekStart: str | None = None) -> dict[str, Any]:
        check_farm(farmId)
        start = weekStart or (st.now() - timedelta(days=7)).date().isoformat()
        return {"farmId": 1, "weekStart": start, "waterUsedM3": 214.5, "rainMm": 4.0 + st.rain_mm,
                "irrigationEvents": 9, "alerts": len(st.suspect), "sensorIncidents": len(st.suspect),
                "zones": [{"zoneId": z["zoneId"], "name": z["name"],
                           "stressDays": 1 if z["zoneId"] == 2 else 0} for z in st.zones.values()],
                "dataProvenance": PROVENANCE}

    @api.get(ep.READINGS)
    def readings(zoneId: int, hours: int = 24) -> dict[str, Any]:
        return {"zoneId": zoneId, "intervalMinutes": 10,
                "readings": st.readings(zoneId, min(max(hours, 1), 240)), "dataProvenance": PROVENANCE}

    @api.post(ep.INGEST)
    def ingest(body: dict[str, Any]) -> dict[str, Any]:
        rows = body.get("readings", [])
        bucket = st.ingested.setdefault(st.zone(body["zoneId"])["zoneId"], [])
        bucket.extend(rows)
        del bucket[:-5000]
        return {"accepted": True, "count": len(rows)}

    # -- demo triggers ------------------------------------------------------------------
    @api.post("/mock/sensor-suspect/{zoneId}")
    def m_suspect(zoneId: int) -> dict[str, bool]:
        st.suspect.add(st.zone(zoneId)["zoneId"])
        return {"ok": True}

    @api.post("/mock/valve-fail/{zoneId}")
    def m_valve(zoneId: int) -> dict[str, bool]:
        st.valve_fail.add(st.zone(zoneId)["zoneId"])
        return {"ok": True}

    @api.post("/mock/reject-commands")
    def m_reject(reason: str = "OUTSIDE_POWER_WINDOW") -> dict[str, bool]:
        st.reject_reason = reason
        return {"ok": True}

    @api.post("/mock/rain")
    def m_rain(mm: float = 12) -> dict[str, bool]:
        rain({"farmId": 1, "rainMm": mm})
        return {"ok": True}

    @api.post("/mock/budget")
    def m_budget(m3: float = 60) -> dict[str, bool]:
        st.budget_m3 = m3
        return {"ok": True}

    @api.post("/mock/reset")
    def m_reset() -> dict[str, bool]:
        st.reset()
        return {"ok": True}

    return api


app = create_app()

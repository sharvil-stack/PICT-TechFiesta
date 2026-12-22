"""REST client for the core backend. The AI service has no database access."""
from __future__ import annotations

import asyncio
import hashlib
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError
from tenacity import AsyncRetrying, retry_if_exception, stop_after_attempt, wait_fixed

from app.config import Settings
from app.core import endpoints as ep
from app.core import schemas as s
from app.core.cache import LastGoodCache

incoming_auth: ContextVar[str | None] = ContextVar("incoming_auth", default=None)


STATUS_CODES = {
    "IRRIGATE": "SOIL_MOISTURE_LOW", "NOT_NEEDED": "MOISTURE_ADEQUATE",
    "SENSOR_UNAVAILABLE": "SENSOR_DATA_UNAVAILABLE", "ZONE_INACTIVE": "ZONE_INACTIVE",
    "INVALID_CONFIGURATION": "INVALID_CONFIGURATION",
}


class CoreError(Exception):
    def __init__(self, code: str, message: str, status: int = 502,
                 reason_codes: list[str] | None = None) -> None:
        super().__init__(message)
        self.code, self.message, self.status = code, message, status
        self.reason_codes = reason_codes or []


def _retryable(exc: BaseException) -> bool:
    return isinstance(exc, CoreError) and exc.code == "CORE_UNAVAILABLE"


class CoreClient:
    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.settings = settings
        self.cache = LastGoodCache()
        self.zone_farms: dict[int, int] = {}
        self.http = httpx.AsyncClient(base_url=settings.core_base_url,
                                      timeout=settings.core_timeout_s, transport=transport)

    async def aclose(self) -> None:
        await self.http.aclose()

    def _headers(self) -> dict[str, str]:
        if self.settings.core_auth_mode == "service_token":
            return {"Authorization": f"Bearer {self.settings.core_service_token.get_secret_value()}"}
        auth = incoming_auth.get()
        return {"Authorization": auth} if auth else {}

    def cache_key(self, path: str) -> str:
        identity = self._headers().get("Authorization", "")
        return hashlib.sha256(identity.encode()).hexdigest()[:16] + path

    async def _send(self, method: str, path: str, **kw: Any) -> Any:
        try:
            r = await self.http.request(method, path, headers=self._headers(), **kw)
        except httpx.TimeoutException as e:
            raise CoreError("CORE_UNAVAILABLE", "The farm server did not answer in time.", 504) from e
        except httpx.HTTPError as e:
            raise CoreError("CORE_UNAVAILABLE", "Cannot reach the farm server.", 503) from e
        if r.status_code >= 500:
            raise CoreError("CORE_UNAVAILABLE", "The farm server reported an error.", 502)
        if r.status_code >= 400:
            try:
                body = r.json()
            except ValueError:
                body = {}
            code = {401: "CORE_AUTH", 403: "CORE_AUTH", 404: "CORE_NOT_FOUND",
                    409: "CORE_REJECTED", 422: "CORE_REJECTED"}.get(r.status_code, "CORE_BAD_REQUEST")
            body = body if isinstance(body, dict) else {}
            raise CoreError(code, str(body.get("message") or f"Core returned {r.status_code}"),
                            r.status_code, list(body.get("reasonCodes") or []))
        if r.status_code == 204:
            return None
        try:
            return r.json()
        except ValueError as e:
            raise CoreError("CORE_BAD_RESPONSE", "The farm server sent an unreadable reply.") from e

    @staticmethod
    def _parse(model: type[BaseModel], data: Any) -> dict[str, Any]:
        try:
            return model.model_validate(data).model_dump(exclude_unset=True)
        except ValidationError as e:
            fields = ", ".join(".".join(map(str, x["loc"])) for x in e.errors()[:3])
            raise CoreError("CORE_BAD_RESPONSE", f"Core payload mismatch in: {fields}") from e

    async def get(self, model: type[BaseModel], path: str, **params: Any) -> dict[str, Any]:
        async for attempt in AsyncRetrying(stop=stop_after_attempt(3), wait=wait_fixed(0.2),
                                           retry=retry_if_exception(_retryable), reraise=True):
            with attempt:
                data = self._parse(model, await self._send("GET", path, params=params or None))
        self.cache.put(self.cache_key(path), data)
        return data

    async def post(self, model: type[BaseModel], path: str, body: dict[str, Any]) -> dict[str, Any]:
        return self._parse(model, await self._send("POST", path, json=body))  # never retried

    async def reachable(self) -> bool:
        try:
            await self.http.get("/", timeout=2)
            return True
        except httpx.HTTPError:
            return False

    async def _live_farm_for_zone(self, zone_id: int) -> int:
        known = self.zone_farms.get(zone_id)
        if known is not None:
            return known
        farms = await self._send("GET", "/api/farms")
        for farm in farms if isinstance(farms, list) else []:
            farm_id = int(farm["id"])
            rows = await self._send("GET", f"/api/farms/{farm_id}/zones")
            for row in rows if isinstance(rows, list) else []:
                self.zone_farms[int(row["id"])] = farm_id
        known = self.zone_farms.get(zone_id)
        if known is None:
            raise CoreError("CORE_NOT_FOUND", f"Zone {zone_id} was not found for this user.", 404)
        return known

    async def _live_calculation(self, farm_id: int, zone_id: int) -> dict[str, Any]:
        return await self._send("GET", f"/api/farms/{farm_id}/irrigation/calculation/zones/{zone_id}")

    async def farm(self, farm_id: int) -> dict[str, Any]:
        if self.settings.mock_core:
            return await self.get(s.Farm, ep.FARM.format(farmId=farm_id))
        raw = await self._send("GET", f"/api/farms/{farm_id}")
        profile = await self._send("GET", "/api/auth/me")
        return {"farmId": raw["id"], "name": raw["name"],
                "language": (profile or {}).get("language", "en"),
                "waterSource": raw.get("waterSource"), "dataProvenance": "LIVE"}

    async def zones(self, farm_id: int) -> list[dict[str, Any]]:
        if self.settings.mock_core:
            return (await self.get(s.ZoneList, ep.ZONES.format(farmId=farm_id)))["zones"]
        rows = await self._send("GET", f"/api/farms/{farm_id}/zones")
        result = [{"zoneId": row["id"], "name": row["name"], "crop": row["crop"],
                   "stage": row.get("growthStage"), "areaM2": row.get("areaM2"),
                   "soilType": row.get("soilType"), "status": row.get("status")}
                  for row in rows]
        for row in result:
            self.zone_farms[int(row["zoneId"])] = farm_id
        cache_path = ep.ZONES.format(farmId=farm_id)
        self.cache.put(self.cache_key(cache_path), {"farmId": farm_id, "zones": result})
        return result

    async def zone_crop(self, zone_id: int) -> str | None:
        """Crop name of a zone (used to pick an analog sector). None when it cannot be found."""
        if self.settings.mock_core:
            return None
        try:
            farm_id = await self._live_farm_for_zone(zone_id)
            return next((z["crop"] for z in await self.zones(farm_id) if z["zoneId"] == zone_id), None)
        except CoreError:
            return None

    async def crops(self) -> list[dict[str, Any]]:
        if self.settings.mock_core:
            return [{"name": n, "maxRootDepthM": d} for n, d in
                    (("Tomato", 1.0), ("Onion", 0.4), ("Sugarcane", 1.2), ("Wheat", 1.2), ("Maize", 1.2))]
        rows = await self._send("GET", "/api/crops")
        return [{"name": r["name"], "maxRootDepthM": float(r.get("maxRootDepthM") or 0.6),
                 "cropType": r.get("cropType"), "allowableDepletion": r.get("allowableDepletion")} for r in rows or []]

    async def soils(self) -> list[dict[str, Any]]:
        if self.settings.mock_core:
            return [{"soilType": t} for t in ("SAND", "SANDY_LOAM", "LOAM", "SILT_LOAM", "CLAY_LOAM", "CLAY")]
        rows = await self._send("GET", "/api/soils")
        return [{"soilType": r["soilType"], "fieldCapacity": r.get("fieldCapacity"),
                 "permanentWiltingPoint": r.get("permanentWiltingPoint")} for r in rows or []]

    def cached_zones(self, farm_id: int) -> list[dict[str, Any]] | None:
        hit = self.cache.get(self.cache_key(ep.ZONES.format(farmId=farm_id)))
        return hit[0]["zones"] if hit else None

    async def zone_status(self, zone_id: int) -> dict[str, Any]:
        if self.settings.mock_core:
            return await self.get(s.ZoneStatus, ep.ZONE_STATUS.format(zoneId=zone_id))
        farm_id = await self._live_farm_for_zone(zone_id)
        zones = await self.zones(farm_id)
        zone = next((z for z in zones if z["zoneId"] == zone_id), None)
        if zone is None:
            raise CoreError("CORE_NOT_FOUND", f"Zone {zone_id} was not found.", 404)
        reading = await self._send(
            "GET", f"/api/farms/{farm_id}/zones/{zone_id}/sensors/readings/latest")
        events = await self._send("GET", f"/api/farms/{farm_id}/control/events/active")
        active = next((e for e in (events or []) if e.get("zoneId") == zone_id), None)
        execution = {
            "state": "RUNNING" if active else "IDLE",
            "targetVolumeL": (active or {}).get("targetVolumeLitres"),
            "deliveredVolumeL": (active or {}).get("waterDeliveredLitres", 0),
            "fault": None,
        }
        layers = []
        if reading:
            layers.append({"depthCm": "sensor reading", "soilMoisturePct": reading.get("soilMoisturePct"),
                           "sensorStatus": reading.get("status", "OK")})
        return {"zoneId": zone_id, "name": zone["name"], "crop": zone["crop"],
                "soilLayers": layers, "execution": execution,
                "lastUpdated": (reading or {}).get("recordedAt"), "dataProvenance": "LIVE"}

    @staticmethod
    def _zone_advice(c: dict[str, Any], meta: dict[str, Any]) -> dict[str, Any]:
        """One Spring ZoneCalculation -> the planner's zone record (no invented numbers)."""
        status = c.get("status")
        res = c.get("result") or {}
        litres = float(res.get("volumeLitres") or 0) if status == "IRRIGATE" else 0.0
        minutes = res.get("estimatedDurationMinutes") if status == "IRRIGATE" else None
        priority = (res.get("priority") or "LOW") if status == "IRRIGATE" else "LOW"
        facts = {k: c.get(k) for k in ("soilMoisturePct", "et0Mm", "kc", "rainfallMm", "flowRateLpm", "message")}
        facts.update({"requiredWaterLitres": litres, "growthStage": c.get("growthStage"),
                      "effectiveRainfallMm": res.get("effectiveRainfallMm"),
                      "currentDepletionMm": res.get("currentDepletionMm"),
                      "projectedDepletionMm": res.get("projectedDepletionMm"),
                      "readilyAvailableWaterMm": res.get("readilyAvailableWaterMm"),
                      "totalAvailableWaterMm": res.get("totalAvailableWaterMm")})
        codes = [STATUS_CODES.get(status, "CALCULATION_UNAVAILABLE")]
        if (res.get("effectiveRainfallMm") or 0) > 0:
            codes.append("RAIN_COUNTED")
        return {"zoneId": c["zoneId"], "name": c.get("zoneName") or meta.get("name") or f"Zone {c['zoneId']}",
                "crop": c.get("crop") or meta.get("crop"), "irrigationRequired": status == "IRRIGATE",
                "adviceStatus": status, "urgency": priority, "priority": priority,
                "requiredWaterM3": litres / 1000, "requiredWaterLitres": litres,
                "runtimeMinutes": float(minutes) if minutes is not None else None, "plannedStart": None,
                "soilMoisturePct": c.get("soilMoisturePct"), "reasonCodes": codes, "explanationFacts": facts,
                "sensorHealth": {"overall": "OK" if status in ("IRRIGATE", "NOT_NEEDED") else "UNKNOWN"},
                "executionState": "UNKNOWN", "dataProvenance": "LIVE"}

    async def recommendations(self, farm_id: int) -> dict[str, Any]:
        if self.settings.mock_core:
            return await self.get(s.Recommendations, ep.RECOMMENDATIONS.format(farmId=farm_id))
        meta = {z["zoneId"]: z for z in await self.zones(farm_id)}
        result: list[dict[str, Any]]
        try:
            calcs = await self._send("GET", f"/api/farms/{farm_id}/irrigation/calculation")
            result = [self._zone_advice(c, meta.get(c["zoneId"], {})) for c in calcs or []]
        except CoreError as e:
            if e.code in ("CORE_UNAVAILABLE", "CORE_AUTH", "CORE_NOT_FOUND"):
                raise
            # Older Spring builds only have the legacy summary: still honest, just less detailed.
            rows = await self._send("GET", f"/api/irrigation/recommendations/{farm_id}")
            result = []
            for row in (rows or {}).get("zones", []):
                litres = float(row.get("requiredWaterLitres") or 0)
                z = meta.get(row["zoneId"], {})
                result.append({
                    "zoneId": row["zoneId"], "name": z.get("name", f"Zone {row['zoneId']}"),
                    "crop": row.get("crop") or z.get("crop"), "irrigationRequired": litres > 0,
                    "adviceStatus": "IRRIGATE" if litres > 0 else "NOT_NEEDED", "urgency": row.get("priority", "LOW"),
                    "priority": row.get("priority", "LOW"), "requiredWaterM3": litres / 1000,
                    "requiredWaterLitres": litres, "runtimeMinutes": None, "plannedStart": None,
                    "soilMoisturePct": row.get("soilMoisture"),
                    "reasonCodes": ["SOIL_MOISTURE_LOW" if litres > 0 else "MOISTURE_ADEQUATE"],
                    "explanationFacts": {"soilMoisturePct": row.get("soilMoisture"), "requiredWaterLitres": litres},
                    "sensorHealth": {"overall": "UNKNOWN"}, "executionState": "UNKNOWN", "dataProvenance": "LIVE"})
        data = {"farmId": farm_id, "zones": result, "dataProvenance": "LIVE"}
        self.cache.put(self.cache_key(ep.RECOMMENDATIONS.format(farmId=farm_id)), data)
        return data

    def cached_recommendations(self, farm_id: int) -> tuple[dict[str, Any], int] | None:
        return self.cache.get(self.cache_key(ep.RECOMMENDATIONS.format(farmId=farm_id)))

    async def plan(self, farm_id: int, days: int = 3) -> dict[str, Any]:
        if self.settings.mock_core:
            return await self.get(s.Plan, ep.PLAN.format(farmId=farm_id), days=days)
        raw = await self._send("GET", f"/api/farms/{farm_id}/irrigation/allocation")
        allocation = raw.get("allocation", {})
        return {"farmId": farm_id, "turns": [], "allocation": allocation,
                "zoneCalculations": raw.get("zoneCalculations", []), "dataProvenance": "LIVE"}

    async def explain(self, zone_id: int) -> dict[str, Any]:
        if self.settings.mock_core:
            return await self.get(s.Explain, ep.EXPLAIN.format(zoneId=zone_id))
        farm_id = await self._live_farm_for_zone(zone_id)
        calc = await self._live_calculation(farm_id, zone_id)
        advice = self._zone_advice({**calc, "zoneId": zone_id}, {})
        return {"zoneId": zone_id, "reasonCodes": advice["reasonCodes"],
                "explanationFacts": advice["explanationFacts"], "dataProvenance": "LIVE",
                "adviceStatus": calc.get("status")}

    async def budget(self, farm_id: int) -> dict[str, Any]:
        if self.settings.mock_core:
            return await self.get(s.Budget, ep.BUDGET.format(farmId=farm_id))
        farm = await self._send("GET", f"/api/farms/{farm_id}")
        usage = await self._send("GET", f"/api/farms/{farm_id}/analytics/water/daily", params={"days": 30})
        return {"farmId": farm_id, "availableM3": float(farm.get("availableWaterLitres") or 0) / 1000,
                "usedM3": float((usage or {}).get("totalLitres") or 0) / 1000,
                "dataProvenance": "LIVE"}

    async def whatif(self, farm_id: int, budget_percent: float, horizon_days: int = 3) -> dict[str, Any]:
        if self.settings.mock_core:
            return await self.post(s.WhatIfResult, ep.WHATIF, {
                "farmId": farm_id, "scenario": "WATER_BUDGET",
                "budgetPercent": budget_percent, "horizonDays": horizon_days})
        farm = await self._send("GET", f"/api/farms/{farm_id}")
        total = float(farm.get("availableWaterLitres") or 0)
        supply = total * (budget_percent / 100)
        raw = await self._send("GET", f"/api/farms/{farm_id}/irrigation/allocation",
                               params={"availableLitres": supply})
        alloc = raw.get("allocation", {})
        zones = [{"zoneId": x.get("zoneId"), "name": x.get("zoneName"),
                  "requiredM3": float(x.get("demandLitres") or 0) / 1000,
                  "allocatedM3": float(x.get("allocatedLitres") or 0) / 1000,
                  "unmetM3": float(x.get("unmetLitres") or 0) / 1000,
                  "priority": x.get("priority")} for x in alloc.get("allocations", [])]
        return {"farmId": farm_id, "budgetPercent": budget_percent,
                "result": {"unmetM3": float(alloc.get("totalUnmetLitres") or 0) / 1000,
                           "waterUsedM3": float(alloc.get("totalAllocatedLitres") or 0) / 1000,
                           "zones": zones}, "reasonCodes": [], "dataProvenance": "LIVE"}

    async def swap_request(self, zone_id: int, token: str, not_at: str | None) -> dict[str, Any]:
        if self.settings.mock_core:
            return await self.post(s.SwapResponse, ep.SWAP_REQUEST,
                                   {"zoneId": zone_id, "confirmationToken": token, "unavailableAt": not_at})
        raise CoreError("CORE_UNSUPPORTED", "The Spring backend does not expose an irrigation turn-swap API yet.", 501)

    async def swap_confirm(self, zone_id: int, alternative_id: str, token: str) -> dict[str, Any]:
        if self.settings.mock_core:
            return await self.post(s.Ack, ep.SWAP_CONFIRM, {
                "zoneId": zone_id, "alternativeId": alternative_id, "confirmationToken": token})
        raise CoreError("CORE_UNSUPPORTED", "The Spring backend does not expose an irrigation turn-swap API yet.", 501)

    async def rain_report(self, farm_id: int, zone_id: int | None, rain_mm: float,
                          source: str) -> dict[str, Any]:
        if self.settings.mock_core:
            return await self.post(s.Ack, ep.RAIN_REPORT, {
                "farmId": farm_id, "zoneId": zone_id, "rainMm": rain_mm, "source": source})
        latest = await self._send("GET", f"/api/farms/{farm_id}/weather/latest")
        if not latest:
            raise CoreError("CORE_UNSUPPORTED", "Record a weather observation first; the Spring API requires temperature and humidity with rainfall.", 501)
        return await self._send("POST", f"/api/farms/{farm_id}/weather", json={
            "temperatureC": latest.get("temperatureC"), "humidityPct": latest.get("humidityPct"),
            "rainfallMm": rain_mm, "et0Mm": latest.get("et0Mm"),
            "conditions": "Farmer-reported rainfall", "observedAt": datetime.now(timezone.utc).isoformat()})

    async def alerts(self, farm_id: int) -> dict[str, Any]:
        if self.settings.mock_core:
            return await self.get(s.Alerts, ep.ALERTS.format(farmId=farm_id))
        rows = await self._send("GET", "/api/notifications", params={"limit": 50})
        return {"farmId": farm_id, "alerts": rows or [], "dataProvenance": "LIVE"}

    async def history(self, zone_id: int, days: int = 7) -> dict[str, Any]:
        if self.settings.mock_core:
            return await self.get(s.History, ep.HISTORY.format(zoneId=zone_id), days=days)
        farm_id = await self._live_farm_for_zone(zone_id)
        since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        rows = await self._send("GET", f"/api/farms/{farm_id}/irrigation/events",
                                params={"zoneId": zone_id, "from": since, "limit": 300})
        now = datetime.now(timezone.utc).isoformat()
        events = [{**e, "start": e.get("startedAt"), "end": e.get("stoppedAt") or now,
                   "deliveredVolumeL": e.get("waterDeliveredLitres", 0)} for e in (rows or [])]
        return {"zoneId": zone_id, "events": events, "dataProvenance": "LIVE"}

    async def command(self, zone_id: int, action: str, minutes: float | None = None,
                      token: str | None = None) -> dict[str, Any]:
        if self.settings.mock_core:
            body: dict[str, Any] = {"zoneId": zone_id, "action": action}
            if minutes is not None:
                body["durationMinutes"] = minutes
            if token:
                body["confirmationToken"] = token
            return await self.post(s.CommandResult, ep.COMMANDS, body)
        farm_id = await self._live_farm_for_zone(zone_id)
        if action.upper() == "STOP":
            data = await self._send("POST", f"/api/farms/{farm_id}/control/zones/{zone_id}/irrigation/stop",
                                    json={"reason": "Stopped by Paali"})
            return {"zoneId": zone_id, "state": data.get("status", "STOPPED") if data else "STOPPED"}
        if action.upper() != "START":
            raise CoreError("CORE_UNSUPPORTED", f"Unsupported irrigation command: {action}", 501)
        if not minutes or minutes <= 0:
            raise CoreError("CORE_BAD_REQUEST", "A positive irrigation duration is required.", 400)
        calc = await self._live_calculation(farm_id, zone_id)
        flow = float(calc.get("flowRateLpm") or 0)
        if flow <= 0:
            raise CoreError("CORE_REJECTED", "The zone has no configured flow rate, so a safe target volume cannot be calculated.", 409)
        target_litres = round(flow * float(minutes), 2)
        data = await self._send("POST", f"/api/farms/{farm_id}/control/zones/{zone_id}/irrigation/start",
                                json={"targetVolumeLitres": target_litres, "manualOverride": False})
        return {"zoneId": zone_id, "state": data.get("status", "RUNNING"),
                "targetVolumeL": target_litres}

    async def ingest(self, zone_id: int, readings: list[dict[str, Any]]) -> dict[str, Any]:
        if self.settings.mock_core:
            return await self.post(s.Ack, ep.INGEST, {"zoneId": zone_id, "readings": readings})
        farm_id = await self._live_farm_for_zone(zone_id)
        sensors = await self._send("GET", f"/api/farms/{farm_id}/zones/{zone_id}/sensors")
        sensor_id = (sensors or [{}])[0].get("sensorId")
        if not sensor_id:
            sensor_id = f"SIM-{zone_id}"
            try:
                await self._send("POST", f"/api/farms/{farm_id}/zones/{zone_id}/sensors",
                                 json={"sensorId": sensor_id, "source": "SIMULATED"})
            except CoreError as e:
                if e.code != "CORE_REJECTED":  # 409 = already registered, which is fine
                    raise
        path = f"/api/farms/{farm_id}/zones/{zone_id}/sensors/readings"
        gate = asyncio.Semaphore(6)

        async def one(row: dict[str, Any]) -> int:
            body = {"sensorId": sensor_id, "soilMoisturePct": row.get("soilMoisturePct"),
                    "soilTemperatureC": row.get("soilTemperatureC", row.get("soilTemp0to7C")),
                    "airTemperatureC": row.get("airTemperatureC", row.get("airTempC")),
                    "humidityPct": row.get("humidityPct"), "recordedAt": row.get("ts") or row.get("recordedAt")}
            if body["soilMoisturePct"] is None:
                return 0  # a dropout row has nothing to store
            async with gate:
                await self._send("POST", path, json=body)
            return 1

        saved = sum(await asyncio.gather(*[one(r) for r in readings]))
        return {"accepted": True, "saved": saved}

    async def weekly_stats(self, farm_id: int, week_start: str | None = None) -> dict[str, Any]:
        if self.settings.mock_core:
            params = {"weekStart": week_start} if week_start else {}
            return await self.get(s.WeeklyStats, ep.WEEKLY_STATS.format(farmId=farm_id), **params)
        data = await self._send("GET", f"/api/farms/{farm_id}/analytics/water/weekly", params={"weeks": 1})
        return {"farmId": farm_id, "weekStart": str(data.get("from") or datetime.now(timezone.utc).date())[:10],
                "waterUsedM3": float(data.get("totalLitres") or 0) / 1000,
                "irrigationEvents": sum(int(p.get("events") or 0) for p in data.get("periods", [])),
                "dataProvenance": "LIVE"}

    async def readings(self, zone_id: int, hours: int = 24) -> dict[str, Any]:
        if self.settings.mock_core:
            return await self.get(s.Readings, ep.READINGS.format(zoneId=zone_id), hours=hours)
        farm_id = await self._live_farm_for_zone(zone_id)
        start = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
        rows = await self._send("GET", f"/api/farms/{farm_id}/zones/{zone_id}/sensors/readings",
                                params={"from": start, "limit": 500})
        weather_rows = await self._send("GET", f"/api/farms/{farm_id}/weather", params={"from": start, "limit": 100})
        weather = max((weather_rows or []), key=lambda x: x.get("observedAt", ""), default={})
        readings = []
        for row in rows or []:
            readings.append({
                **row, "ts": row.get("recordedAt"),
                "airTempC": row.get("airTemperatureC", weather.get("temperatureC")),
                "humidityPct": row.get("humidityPct", weather.get("humidityPct")),
                "rainMm": weather.get("rainfallMm") if weather.get("rainfallMm") is not None else 0.0,
                "soilTemp0to7C": row.get("soilTemperatureC"),
                "soilTemp7to18C": None,
            })
        return {"zoneId": zone_id, "intervalMinutes": 10, "readings": readings,
                "dataProvenance": "LIVE"}

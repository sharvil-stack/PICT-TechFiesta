"""Tool implementations. Every number comes from the core or the local ML models."""
from __future__ import annotations

import asyncio
import logging
import uuid
from dataclasses import dataclass, field
from typing import Any

from pydantic import ValidationError

from app.agent import actions, intents
from app.agent.sessions import Session
from app.agent.tool_schemas import TOOLS
from app.api.errors import ServiceError
from app.core.client import CoreClient, CoreError
from app.i18n import units as u
from app.ml.schemas import AnomalyRequest, PredictRequest
from app.ml.service import MLService

log = logging.getLogger(__name__)
TOOL_TIMEOUT_S = 6.0
Result = dict[str, Any]


@dataclass
class Context:
    core: CoreClient
    ml: MLService
    reports: Any
    session: Session
    farm_id: int
    zone_id: int | None
    lang: str
    ttl: int = 120
    trace: list[Result] = field(default_factory=list)


def zone_matches(zone: dict[str, Any], key: str) -> bool:
    """Match by id, name, crop, or a crop alias in en/hi/mr ('cane', 'कांदा', 'प्याज')."""
    key = key.strip().lower()
    crop = intents.crop_in(key)
    return (key in (str(zone["zoneId"]), zone["name"].lower(), zone["crop"].lower())
            or (crop is not None and crop == zone["crop"].lower()))


class Toolbox:
    def __init__(self, ctx: Context) -> None:
        self.c = ctx

    async def resolve(self, zone: str | None, required: bool = True) -> dict[str, Any] | None:
        zones = await self.c.core.zones(self.c.farm_id)
        if zone:
            for z in zones:
                if zone_matches(z, str(zone)):
                    return z
            raise ToolError("ZONE_REQUIRED", "Unknown zone.")
        for z in zones:
            if z["zoneId"] == self.c.zone_id:
                return z
        if len(zones) == 1:
            return zones[0]
        if required:
            raise ToolError("ZONE_REQUIRED", "Which zone?")
        return None

    async def run(self, name: str, args: dict[str, Any]) -> Result:
        loop = asyncio.get_running_loop()
        started = loop.time()
        try:
            if name not in TOOLS:
                raise ToolError("UNKNOWN_TOOL", f"No tool named {name}.")
            parsed = TOOLS[name][0].model_validate(args)
            call = getattr(self, name)(parsed)
            # STOP is never cut short by the tool timeout.
            result = await (call if name == "stop_irrigation" else asyncio.wait_for(call, TOOL_TIMEOUT_S))
        except ValidationError as e:
            result = {"error": "INVALID_ARGUMENTS", "message": str(e.errors()[0]["msg"])}
        except ToolError as e:
            result = {"error": e.code, "message": str(e)}
        except CoreError as e:
            result = {"error": e.code, "message": e.message, "reasonCodes": e.reason_codes}
        except ServiceError as e:
            result = {"error": e.code, "message": e.message}
        except TimeoutError:
            result = {"error": "TOOL_TIMEOUT", "message": "The tool took too long."}
        except Exception as e:  # a bug in one tool must never turn the whole chat into a 500
            log.exception("tool %s crashed", name)
            result = {"error": "TOOL_FAILED", "message": f"{type(e).__name__}: {e}"}
        self.c.trace.append({"tool": name, "args": args, "ok": "error" not in result,
                             "ms": int((loop.time() - started) * 1000)})
        return result

    async def get_farm_overview(self, a: Any) -> Result:
        farm = await self.c.core.farm(self.c.farm_id)
        return {"farm": farm.get("name"), "zones": await self.c.core.zones(self.c.farm_id)}

    async def get_today_plan(self, a: Any) -> Result:
        source, age = "live", 0
        try:
            data = await self.c.core.recommendations(self.c.farm_id)
        except CoreError as e:
            cached = self.c.core.cached_recommendations(self.c.farm_id)
            if e.code != "CORE_UNAVAILABLE" or not cached:
                raise
            data, age, source = cached[0], cached[1], "cache"
        zones = data["zones"]
        wanted = str(a.zone or self.c.zone_id or "").lower()
        if wanted:
            zones = [z for z in zones if zone_matches({**z, "crop": str(z.get("crop", "")),
                                                       "name": str(z.get("name", ""))}, wanted)] or zones
        keys = ("zoneId", "name", "crop", "irrigationRequired", "priority", "runtimeMinutes",
                "requiredWaterM3", "plannedStart", "adviceStatus", "dataProvenance")
        return {"source": source, "cacheAgeMinutes": age, "zones": [
            {**{k: z.get(k) for k in keys}, "sensorHealth": (z.get("sensorHealth") or {}).get("overall")}
            for z in zones]}

    async def explain_recommendation(self, a: Any) -> Result:
        zone = await self.resolve(a.zone, required=False)
        if zone is None:
            recs = (await self.c.core.recommendations(self.c.farm_id))["zones"]
            zone = next((z for z in recs if z["irrigationRequired"]), recs[0])
        data = await self.c.core.explain(zone["zoneId"])
        facts = data.get("explanationFacts", {})
        return {"zoneId": zone["zoneId"], "name": zone["name"], "reasonCodes": data["reasonCodes"],
                "facts": facts, "reasons": [u.reason(c, self.c.lang, facts) for c in data["reasonCodes"]]}

    async def get_zone_status(self, a: Any) -> Result:
        zone = await self.resolve(a.zone, required=False)
        if zone is None:  # prefer the zone that is doing something
            statuses = await asyncio.gather(*[self.c.core.zone_status(z["zoneId"])
                                              for z in await self.c.core.zones(self.c.farm_id)])
            busy = ("RUNNING", "COMMANDED", "VALVE_CONFIRMED", "FAULTED")
            finished = [x for x in statuses if x["execution"]["state"] in ("COMPLETED", "ABORTED", "DELIVERY_MEASURED")
                        and (x["execution"].get("deliveredVolumeL") or 0) > 0]
            s = next((x for x in statuses if x["execution"]["state"] in busy), (finished or statuses)[0])
        else:
            s = await self.c.core.zone_status(zone["zoneId"])
        e = s["execution"]
        return {"zoneId": s["zoneId"], "name": s["name"], "state": e["state"], "fault": e.get("fault"),
                "deliveredVolumeL": e.get("deliveredVolumeL"), "targetVolumeL": e.get("targetVolumeL"),
                "lastUpdated": s.get("lastUpdated"), "dataProvenance": s.get("dataProvenance")}

    async def get_water_budget(self, a: Any) -> Result:
        return await self.c.core.budget(self.c.farm_id)

    async def run_what_if(self, a: Any) -> Result:
        data = await self.c.core.whatif(self.c.farm_id, a.budgetPercent)
        r = data["result"]
        zones = r.get("zones", [])
        return {"budgetPercent": data["budgetPercent"], "unmetM3": r.get("unmetM3", 0),
                "waterUsedM3": r.get("waterUsedM3"), "zones": zones,
                "priorityZone": zones[0]["name"] if zones else "", "reasonCodes": data.get("reasonCodes", []),
                "reasons": [u.reason(c, self.c.lang) for c in data.get("reasonCodes", [])]}

    async def get_alerts(self, a: Any) -> Result:
        data = await self.c.core.alerts(self.c.farm_id)
        names = {z["zoneId"]: z["name"] for z in await self.c.core.zones(self.c.farm_id)}
        return {"alerts": [{**x, "name": names.get(x.get("zoneId"), "")} for x in data["alerts"]]}

    async def get_irrigation_history(self, a: Any) -> Result:
        zone = await self.resolve(a.zone)
        assert zone
        events = (await self.c.core.history(zone["zoneId"], a.days))["events"]
        return {"name": zone["name"], "days": a.days, "events": events,
                "totalVolumeL": round(sum(e.get("deliveredVolumeL", 0) for e in events))}

    async def get_ml_estimate(self, a: Any) -> Result:
        zone = await self.resolve(a.zone, required=False)
        if zone is None:
            if a.model != "sensor_anomaly":
                raise ToolError("ZONE_REQUIRED", "Which zone?")
            zone = (await self.c.core.zones(self.c.farm_id))[0]
        if a.model == "sensor_anomaly":
            r = await self.c.ml.anomaly(AnomalyRequest(zoneId=zone["zoneId"]))
        else:
            r = await self.c.ml.predict(a.model, PredictRequest(zoneId=zone["zoneId"]))
        r.pop("inputsUsed", None)
        r.pop("latencyMs", None)
        return {"kind": a.model, "name": zone["name"], **r}

    async def get_weekly_report(self, a: Any) -> Result:
        report = await self.c.reports.weekly(self.c.farm_id, self.c.lang, use_llm=False)
        return {"narrative": report["narrative"], "recommendations": report["recommendations"],
                "stats": report["stats"]}

    async def report_rain(self, a: Any) -> Result:
        zone = await self.resolve(a.zone, required=False) if a.zone else None
        await self.c.core.rain_report(self.c.farm_id, zone["zoneId"] if zone else None, a.rainMm, "farmer")
        return {"accepted": True, "rainMm": a.rainMm}

    async def propose_start_irrigation(self, a: Any) -> Result:
        zone = await self.resolve(a.zone)
        assert zone
        minutes = a.durationMinutes
        if minutes is None:  # use the engine's runtime, never an invented one
            recs = (await self.c.core.recommendations(self.c.farm_id))["zones"]
            minutes = next((z.get("runtimeMinutes") for z in recs if z["zoneId"] == zone["zoneId"]), None)
            if not minutes:
                raise ToolError("DURATION_REQUIRED", "Ask for how long.")
        result = {"zoneId": zone["zoneId"], "name": zone["name"], "durationMinutes": minutes}
        summary = u.msg("start_propose", self.c.lang, name=zone["name"],
                        duration=u.duration(minutes, self.c.lang))
        actions.propose(self.c.session, "start", result, summary, str(uuid.uuid4()), self.c.ttl)
        return result

    async def propose_swap_turn(self, a: Any) -> Result:
        zone = await self.resolve(a.zone, required=False)
        if zone is None:
            turns = (await self.c.core.plan(self.c.farm_id))["turns"]
            if not turns:
                raise ToolError("NO_TURN", "No scheduled turn.")
            zone = await self.resolve(str(min(turns, key=lambda t: t["start"])["zoneId"]))
        assert zone
        token = str(uuid.uuid4())
        data = await self.c.core.swap_request(zone["zoneId"], token, a.unavailableAt)
        if not data["alternatives"]:
            raise ToolError("NO_ALTERNATIVE", "No other slot.")
        first = data["alternatives"][0]
        result = {"zoneId": zone["zoneId"], "name": zone["name"], "alternatives": data["alternatives"]}
        times = [u.clock(x["start"], self.c.lang) for x in data["alternatives"]]
        summary = u.msg("swap_propose", self.c.lang, name=zone["name"], time=times[0], other=times[-1])
        actions.propose(self.c.session, "swap", {
            "zoneId": zone["zoneId"], "name": zone["name"], "alternativeId": first["alternativeId"],
            "start": first["start"]}, summary, token, self.c.ttl)
        return result

    async def stop_irrigation(self, a: Any) -> Result:
        """Always allowed, never needs confirmation. Without a zone, every zone is stopped."""
        stopped: list[str] = []
        failed = False
        cached = self.c.core.cached_zones(self.c.farm_id)  # do not wait on a slow core for names
        try:
            zones = cached if cached else await self.c.core.zones(self.c.farm_id)
        except CoreError:
            zones = ([{"zoneId": self.c.zone_id, "name": str(self.c.zone_id), "crop": ""}]
                     if self.c.zone_id else [])
            failed = not zones
        wanted = str(a.zone or "").lower()
        chosen = [z for z in zones if not wanted or zone_matches(z, wanted)] or zones

        async def stop(z: dict[str, Any]) -> None:
            nonlocal failed
            for attempt in (1, 2):  # STOP is idempotent, so one retry is safe
                try:
                    await self.c.core.command(z["zoneId"], "STOP")
                    stopped.append(z["name"])
                    return
                except CoreError as e:
                    log.error("STOP failed zone=%s code=%s attempt=%d", z["zoneId"], e.code, attempt)
            failed = True

        await asyncio.gather(*[stop(z) for z in chosen])
        self.c.session.pending = None
        log.warning("STOP requested farm=%s stopped=%d failed=%s", self.c.farm_id, len(stopped), failed)
        return {"stopped": stopped, "failed": failed}


class ToolError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code

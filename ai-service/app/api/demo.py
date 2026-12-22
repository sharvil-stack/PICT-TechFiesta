from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.api.deps import Services, services
from app.api.errors import ServiceError
from app.config import ROOT
from app.i18n import units as u
from app.ml.features import parse_ts
from app.ml.rules import check_series
from app.simulation import ZONES, generate

router = APIRouter()


@router.get("/demo")
async def demo() -> FileResponse:
    return FileResponse(ROOT / "app" / "static" / "demo.html")


@router.get("/v1/demo/zones")
async def zones(farmId: int = 1, s: Services = Depends(services)) -> dict[str, Any]:
    items = await s.core.zones(farmId)
    return {"zones": [{**z, "status": await s.core.zone_status(z["zoneId"])} for z in items]}


@router.get("/v1/demo/zone-status")
async def zone_status(zoneId: int, farmId: int = 1, s: Services = Depends(services)) -> dict[str, Any]:
    if zoneId not in {z["zoneId"] for z in await s.core.zones(farmId)}:
        raise ServiceError("NOT_FOUND", "That zone is not part of this farm.", 404)
    return await s.core.zone_status(zoneId)


@router.get("/v1/demo/overview")
async def overview(farmId: int = 1, s: Services = Depends(services)) -> dict[str, Any]:
    """Zones with live status and the current recommendation, plus the water budget (for the UI dashboard)."""
    recs = {r["zoneId"]: r for r in (await s.core.recommendations(farmId))["zones"]}
    zones = [{**z, "status": await s.core.zone_status(z["zoneId"]), "recommendation": recs.get(z["zoneId"])}
             for z in await s.core.zones(farmId)]
    return {"zones": zones, "budget": await s.core.budget(farmId)}


class WhatIfBody(BaseModel):
    budgetPercent: float = Field(ge=0, le=100)
    language: str = "en"
    farmId: int = 1


@router.post("/v1/demo/whatif")
async def whatif(body: WhatIfBody, s: Services = Depends(services)) -> dict[str, Any]:
    lang = body.language if body.language in u.LANGS else "en"
    data = await s.core.whatif(body.farmId, body.budgetPercent)
    return {**data, "reasons": [u.reason(c, lang) for c in data.get("reasonCodes", [])]}


DEFAULT_FAULTS = "flatline:2:30:14,spike:1:20:4,drift:3:10:20,dropout:1:36:6"


def _dev_only(s: Services) -> None:
    if s.settings.app_env != "dev":
        raise ServiceError("NOT_FOUND", "Not found", 404)


def _rows(days: int, seed: int, faults: str) -> list[dict[str, Any]]:
    try:
        return generate(days, seed, [f for f in faults.split(",") if f])
    except (ValueError, KeyError) as e:
        raise ServiceError("VALIDATION_ERROR", "faults must look like kind:zone:startHour:hours", 422) from e


@router.get("/v1/demo/simulate")
async def simulate(days: int = Query(1, ge=1, le=5), seed: int = 42, faults: str = DEFAULT_FAULTS,
                   s: Services = Depends(services)) -> dict[str, Any]:
    """Generate simulator output and show how the sensor rules judge each zone's last 24 h."""
    _dev_only(s)
    rows = _rows(days, seed, faults)
    cfg = s.ml.thresholds["soil_sensor"]
    zones = []
    for zone in ZONES:
        mine = [r for r in rows if r["zoneId"] == zone]
        last24 = [(r["ts"], r["soilMoisturePct"]) for r in mine[-144:]]
        label, hits = check_series(last24, parse_ts(mine[-1]["ts"]), cfg)
        counts: dict[str, int] = {}
        for r in mine:
            counts[r["fault"]] = counts.get(r["fault"], 0) + 1
        zones.append({"zoneId": zone, "verdict": {"label": label, "hits": hits}, "faultCounts": counts,
                      "series": [{"ts": r["ts"], "value": r["soilMoisturePct"], "fault": r["fault"]} for r in mine]})
    return {"days": days, "seed": seed, "faults": faults, "zones": zones}


@router.post("/v1/demo/simulate/send")
async def simulate_send(days: int = Query(1, ge=1, le=5), seed: int = 42, faults: str = DEFAULT_FAULTS,
                        s: Services = Depends(services)) -> dict[str, Any]:
    """Post the same simulated readings to the core's ingest endpoint."""
    _dev_only(s)
    rows = _rows(days, seed, faults)
    for zone in ZONES:
        mine = [{k: v for k, v in r.items() if k not in ("zoneId", "fault")} for r in rows if r["zoneId"] == zone]
        for i in range(0, len(mine), 500):
            await s.core.ingest(zone, mine[i:i + 500])
    return {"sent": len(rows)}


class SeedBody(BaseModel):
    farmId: int
    zoneId: int
    hours: int = Field(30, ge=2, le=72)
    seed: int = 7


@router.post("/v1/demo/seed-history")
async def seed_history(body: SeedBody, s: Services = Depends(services)) -> dict[str, Any]:
    """Demo helper: fill the last N hours with believable sensor readings so the forecast models have history.

    The series ends at the plot's latest real reading (or 22%) and dries slowly with the daytime heat.
    """
    import math
    import random
    from datetime import datetime, timedelta, timezone

    _dev_only(s)
    if body.zoneId not in {z["zoneId"] for z in await s.core.zones(body.farmId)}:
        raise ServiceError("NOT_FOUND", "That plot is not part of this farm.", 404)
    end_value = 22.0
    try:
        recent = [r for r in (await s.core.readings(body.zoneId, 2))["readings"]
                  if r.get("soilMoisturePct") is not None and r.get("ts")]
        if recent:
            end_value = float(max(recent, key=lambda r: r["ts"])["soilMoisturePct"])
    except Exception:  # no readings yet is the normal case for a new plot
        pass
    rng = random.Random(body.seed + body.zoneId)
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    steps = body.hours * 6
    rows, v = [], min(max(end_value, 8.0), 44.0)
    for i in range(steps):  # walk backwards from now: earlier readings were slightly wetter
        t = now - timedelta(minutes=10 * i)
        local = t + timedelta(hours=5.5)
        sun = max(0.0, math.sin(2 * math.pi * (local.hour + local.minute / 60 - 8) / 24))
        rows.append({"ts": t.isoformat().replace("+00:00", "Z"), "soilMoisturePct": round(min(max(v, 6.0), 45.0), 2),
                     "soilTemperatureC": round(23 + 5 * sun + rng.gauss(0, 0.2), 2),
                     "airTemperatureC": round(22 + 9 * sun + rng.gauss(0, 0.3), 2),
                     "humidityPct": round(min(95.0, max(20.0, 70 - 30 * sun + rng.gauss(0, 1.0))), 1)})
        v += 0.008 + 0.02 * sun + rng.gauss(0, 0.04)
    rows.reverse()
    result = await s.core.ingest(body.zoneId, rows)
    return {"requested": len(rows), "saved": result.get("saved", len(rows)), "hours": body.hours}

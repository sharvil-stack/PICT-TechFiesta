"""In-memory farm used by the mock core. All numbers are synthetic demo data."""
from __future__ import annotations

import math
import os
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Any

IST = timezone(timedelta(hours=5, minutes=30))
PROVENANCE = "synthetic"


class Rejected(Exception):
    def __init__(self, message: str, reason: str, status: int = 409) -> None:
        self.message, self.reason, self.status = message, reason, status


def _zone(zid: int, name: str, crop: str, stage: str, area: float, depletion: float, taw: float,
          required: bool, m3: float, minutes: int, priority: str, ky: float, base: float,
          flow: float) -> dict[str, Any]:
    return dict(zoneId=zid, name=name, crop=crop, stage=stage, areaHa=area, depletionMm=depletion,
                tawMm=taw, required=required, m3=m3, minutes=minutes, priority=priority, ky=ky,
                base=base, flow=flow)


class State:
    def __init__(self, clock: Callable[[], datetime] | None = None) -> None:
        self.clock = clock or (lambda: datetime.now(IST))
        self.warp = float(os.getenv("MOCK_TIME_WARP", "60"))  # simulated seconds per real second
        self.reset()

    def reset(self) -> None:
        self.zones = {z["zoneId"]: z for z in [
            _zone(1, "Cane plot A", "Sugarcane", "grand_growth", 0.4, 28.2, 135, True, 53.3, 267,
                  "HIGH", 1.2, 72, 205),
            _zone(2, "Onion plot", "Onion", "bulb_development", 0.3, 18.0, 60, True, 40.0, 180,
                  "HIGH", 1.1, 38, 222),
            _zone(3, "Tomato plot", "Tomato", "flowering", 0.2, 9.0, 80, False, 0.0, 0,
                  "MEDIUM", 1.05, 60, 150)]}
        self.budget_m3 = 120.0
        self.used_m3 = 36.5
        self.runs: dict[int, dict[str, Any]] = {}
        self.suspect: set[int] = set()
        self.valve_fail: set[int] = set()
        self.reject_reason: str | None = None
        self.rain_mm = 0.0
        self.extra_alerts: list[dict[str, Any]] = []
        self.ingested: dict[int, list[dict[str, Any]]] = {}
        self.swaps: dict[str, dict[str, Any]] = {}
        self.turn_start: dict[int, datetime] = {}

    def zone(self, zid: int) -> dict[str, Any]:
        if zid not in self.zones:
            raise Rejected("Zone not found", "ZONE_NOT_FOUND", 404)
        return self.zones[zid]

    def now(self) -> datetime:
        return self.clock()

    def next_start(self, zid: int) -> datetime:
        if zid in self.turn_start:
            return self.turn_start[zid]
        t = self.now().replace(hour=22, minute=0, second=0, microsecond=0)
        if t < self.now():
            t += timedelta(days=1)
        offset = 0
        for other in self.zones.values():
            if other["zoneId"] == zid:
                break
            offset += other["minutes"]
        return t + timedelta(minutes=offset % 480)

    # -- execution lifecycle ----------------------------------------------------------
    def execution(self, zid: int) -> dict[str, Any]:
        run = self.runs.get(zid)
        if not run:
            return {"state": "RECOMMENDED" if self.zone(zid)["required"] else "COMPLETED",
                    "valveConfirmed": False, "targetVolumeL": 0, "deliveredVolumeL": 0,
                    "flowLpm": 0, "fault": None}
        flow = self.zones[zid]["flow"]
        end = run.get("stoppedAt") or self.now()
        elapsed = max(0.0, (end - run["start"]).total_seconds() * self.warp)
        total = run["minutes"] * 60
        delivered = round(flow * min(max(elapsed - 10, 0), total) / 60)
        fault = None
        if run.get("fail") and elapsed >= 5:
            state, delivered, fault = "FAULTED", 0, "VALVE_NOT_CONFIRMED"
        elif run.get("stoppedAt"):
            state = "ABORTED"
        elif elapsed < 5:
            state = "COMMANDED"
        elif elapsed < 10:
            state = "VALVE_CONFIRMED"
        elif elapsed < total + 10:
            state = "RUNNING"
        else:
            state = "COMPLETED"
        return {"state": state, "commandedAt": run["start"].isoformat(timespec="seconds"),
                "valveConfirmed": state in ("VALVE_CONFIRMED", "RUNNING", "COMPLETED"),
                "targetVolumeL": round(flow * run["minutes"]), "deliveredVolumeL": delivered,
                "flowLpm": flow if state == "RUNNING" else 0, "fault": fault}

    def command(self, zid: int, action: str, minutes: float | None, token: str | None) -> str:
        self.zone(zid)
        if action == "STOP":
            run = self.runs.get(zid)
            if run and self.execution(zid)["state"] in ("COMMANDED", "VALVE_CONFIRMED", "RUNNING"):
                run["stoppedAt"] = self.now()
                return "ABORTED"
            return self.execution(zid)["state"]
        if not token:
            raise Rejected("A confirmation token is required to start.", "CONFIRMATION_REQUIRED")
        if self.reject_reason:
            raise Rejected("Start rejected by the farm controller.", self.reject_reason)
        if not minutes or not 0 < minutes <= 480:
            raise Rejected("Duration must be between 1 and 480 minutes.", "SAFETY_INTERLOCK")
        if any(self.execution(z)["state"] in ("COMMANDED", "VALVE_CONFIRMED", "RUNNING")
               for z in self.runs):
            raise Rejected("Another zone is already running on this pump.", "PUMP_BUSY")
        self.runs[zid] = {"start": self.now(), "minutes": minutes, "fail": zid in self.valve_fail}
        return "COMMANDED"

    # -- sensors ------------------------------------------------------------------------
    def sensor_status(self, zid: int) -> str:
        return "SUSPECT" if zid in self.suspect else "OK"

    def events(self, zid: int, days: int) -> list[dict[str, Any]]:
        z = self.zone(zid)
        today = self.now().replace(hour=6, minute=0, second=0, microsecond=0)
        out = []
        for d in range(days, 0, -1):
            if d % 2 == 0:
                start = today - timedelta(days=d)
                out.append({"start": start.isoformat(), "end": (start + timedelta(minutes=60)).isoformat(),
                            "deliveredVolumeL": round(z["flow"] * 60), "state": "COMPLETED"})
        return out

    def readings(self, zid: int, hours: int) -> list[dict[str, Any]]:
        z = self.zone(zid)
        end = self.now().replace(second=0, microsecond=0)
        end -= timedelta(minutes=end.minute % 10)
        rows = []
        for i in range(hours * 6, -1, -1):
            t = end - timedelta(minutes=10 * i)
            h = t.hour + t.minute / 60
            day = math.sin(2 * math.pi * (h - 9) / 24)
            moisture = z["base"] + 4 * math.cos(2 * math.pi * h / 24) + 0.4 * math.sin(i)
            if zid in self.suspect:
                moisture = z["base"]
            rows.append({
                "ts": t.isoformat(), "sensorId": f"S{zid}", "soilMoisturePct": round(moisture, 2),
                "ecUsCm": 180.0, "ph": None, "airTempC": round(24 + 6 * day, 2),
                "humidityPct": round(60 - 15 * day, 1), "rainMm": 0.0, "pressureHpa": 1012.0,
                "windKmh": 8.0, "radiationWm2": round(max(0.0, 600 * day), 1),
                "soilTemp0to7C": round(25 + 4 * day, 2), "soilTemp7to18C": round(25 + 2 * day, 2)})
        return rows + self.ingested.get(zid, [])

    # -- allocation ---------------------------------------------------------------------
    def whatif(self, percent: float) -> dict[str, Any]:
        order = sorted((z for z in self.zones.values() if z["required"]),
                       key=lambda z: (z["zoneId"] != 2, -z["ky"]))  # onion bulbing is most sensitive
        left = self.budget_m3 * percent / 100
        zones, weighted, total_weight = [], 0.0, 0.0
        for z in order:
            given = round(min(z["m3"], left), 1)
            left -= given
            weighted += (z["m3"] - given) * z["ky"]
            total_weight += z["m3"] * z["ky"]
            zones.append({"zoneId": z["zoneId"], "name": z["name"], "requiredM3": z["m3"],
                          "allocatedM3": given})
        need = round(sum(z["requiredM3"] for z in zones), 1)
        used = round(sum(z["allocatedM3"] for z in zones), 1)
        return {"farmId": 1, "scenario": "WATER_BUDGET", "budgetPercent": percent, "horizonDays": 3,
                "baseline": {"waterUsedM3": need, "unmetM3": 0.0, "stressProxy": 0.0},
                "result": {"waterUsedM3": used, "unmetM3": round(need - used, 1),
                           "stressProxy": round(weighted / total_weight, 2), "zones": zones},
                "reasonCodes": ["PRIORITISED_BY_CROP_STAGE"] if used < need else [],
                "dataProvenance": PROVENANCE}

    def swap_options(self, zid: int) -> list[dict[str, Any]]:
        start = self.next_start(zid)
        out = []
        for hours in (2, 3):
            slot = start + timedelta(hours=hours)
            alt = {"alternativeId": f"z{zid}-{int(slot.timestamp())}", "zoneId": zid, "start": slot.isoformat()}
            self.swaps[alt["alternativeId"]] = alt
            out.append(alt)
        return out

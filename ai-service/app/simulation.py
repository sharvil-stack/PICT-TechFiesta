"""Seeded synthetic farm data with fault injection (used by scripts/simulate_farm.py and the demo UI)."""
from __future__ import annotations

import math
import random
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
ZONES = {1: 72.0, 2: 38.0, 3: 60.0}  # zone -> typical moisture (sensor scale, as in the demo core)


def generate(days: int, seed: int, faults: list[str], start: datetime | None = None) -> list[dict]:
    rng = random.Random(seed)
    start = start or datetime(2026, 12, 15, 0, 0, tzinfo=IST)
    plan = []
    for f in faults:
        kind, zone, hour, length = f.split(":")
        plan.append((kind, int(zone), int(hour), int(length)))
    rows: list[dict] = []
    rain_hours = {rng.randrange(days * 24) for _ in range(max(1, days // 2))}
    state = dict(ZONES)
    stuck: dict[int, float] = {}
    for step in range(days * 144):
        t = start + timedelta(minutes=10 * step)
        hour = step / 6
        diurnal = math.sin(2 * math.pi * (t.hour + t.minute / 60 - 9) / 24)
        rain = 3.0 if int(hour) in rain_hours and step % 6 == 0 else 0.0
        for zone, base in ZONES.items():
            state[zone] += -0.012 * (1 + max(diurnal, 0)) + (0.5 * rain) + rng.gauss(0, 0.05)
            state[zone] = min(max(state[zone], base - 25), base + 12)
            value, label = state[zone], "none"
            for kind, z, begin, length in plan:
                if z == zone and begin <= hour < begin + length:
                    label = kind
                    if kind == "flatline":
                        value = stuck.setdefault(zone, value)
                    elif kind == "spike" and rng.random() < 0.15:
                        value += rng.choice((-1, 1)) * rng.uniform(40, 60)
                    elif kind == "drift":
                        value += 0.08 * (hour - begin) * 6
                    elif kind == "dropout" and rng.random() < 0.7:
                        value = None
            if label != "flatline":
                stuck.pop(zone, None)
            rows.append({"zoneId": zone, "ts": t.isoformat(), "sensorId": f"S{zone}",
                         "soilMoisturePct": None if value is None else round(value, 2), "ecUsCm": 180.0, "ph": None,
                         "airTempC": round(24 + 6 * diurnal + rng.gauss(0, 0.3), 2),
                         "humidityPct": round(60 - 15 * diurnal, 1), "rainMm": rain, "pressureHpa": 1012.0,
                         "windKmh": round(8 + rng.gauss(0, 1), 1), "radiationWm2": round(max(0.0, 600 * diurnal), 1),
                         "soilTemp0to7C": round(25 + 4 * diurnal, 2), "soilTemp7to18C": round(25 + 2 * diurnal, 2),
                         "fault": label})
    return rows

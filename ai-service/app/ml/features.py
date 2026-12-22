"""Contract data -> the models' ordered features. Nothing is silently defaulted."""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np

IST = timezone(timedelta(hours=5, minutes=30))


class FeatureError(Exception):
    def __init__(self, message: str, missing: list[str] | None = None) -> None:
        super().__init__(message)
        self.missing = missing or []


def parse_ts(value: str) -> datetime:
    t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return t.replace(tzinfo=IST) if t.tzinfo is None else t.astimezone(IST)


def litres_between(events: list[dict[str, Any]], start: datetime, end: datetime) -> float:
    total = 0.0
    for e in events:
        a, b = parse_ts(e["start"]), parse_ts(e["end"])
        span = (b - a).total_seconds()
        overlap = (min(b, end) - max(a, start)).total_seconds()
        if span > 0 and overlap > 0:
            total += float(e["deliveredVolumeL"]) * overlap / span
    return total


def day_period(hour: int) -> int:
    return 0 if 5 <= hour < 12 else 1 if 12 <= hour < 17 else 2 if 17 <= hour < 21 else 3


def build_features(readings: list[dict[str, Any]], events: list[dict[str, Any]] | None,
                   sector: int, fmap: dict[str, Any], names: list[str]) -> tuple[dict[str, float], list[str]]:
    """Return (features in model order, names left for the pipeline's imputer)."""
    fields = fmap["reading_fields"]
    moisture_key = fields["soil_moisture"]
    rows = sorted(((parse_ts(r["ts"]), r) for r in readings if r.get("ts")), key=lambda x: x[0])
    series = [(t, float(r[moisture_key])) for t, r in rows if r.get(moisture_key) is not None]
    if not series:
        raise FeatureError("No soil-moisture readings available.", [moisture_key])
    now, current = series[-1]
    covered = (now - series[0][0]).total_seconds() / 3600
    if covered < fmap["min_history_hours"]:
        raise FeatureError(f"Need at least {fmap['min_history_hours']} h of readings, got {covered:.1f} h.",
                           ["24h_history"])
    if events is None:
        raise FeatureError("Irrigation history is unavailable.", ["irrigationEvents"])
    if sector not in fmap["class_thresholds"]:
        raise FeatureError(f"analog_sector must be one of 1-5, got {sector}.", ["analog_sector"])

    def window(hours: float) -> list[tuple[datetime, float]]:
        return [x for x in series if x[0] > now - timedelta(hours=hours)]

    def lag(hours: float) -> float:
        target = now - timedelta(hours=hours)
        t, v = min(series, key=lambda x: abs((x[0] - target).total_seconds()))
        return v if abs((t - target).total_seconds()) <= 1800 else math.nan

    last = rows[-1][1]
    out: dict[str, float] = {}
    for feature, field in fields.items():
        value = last.get(field)
        out[feature] = math.nan if value is None else float(value)
    out["soil_moisture"] = current
    hour = now.hour + now.minute / 60
    doy = now.timetuple().tm_yday
    out.update({
        "quarter": (now.month - 1) // 3 + 1, "day_period": day_period(now.hour), "sector": sector,
        "current_class": sum(current >= x for x in fmap["class_thresholds"][sector]),
        "water_vol_past_4h": litres_between(events, now - timedelta(hours=4), now),
        "water_vol_past_24h": litres_between(events, now - timedelta(hours=24), now),
        "hour_sin": math.sin(2 * math.pi * hour / 24), "hour_cos": math.cos(2 * math.pi * hour / 24),
        "doy_sin": math.sin(2 * math.pi * doy / 365.25), "doy_cos": math.cos(2 * math.pi * doy / 365.25),
    })
    for h in (1, 3, 6, 24):
        out[f"sm_lag_{h}h"] = lag(h)
    for h in (1, 6, 24):
        out[f"sm_diff_{h}h"] = current - out[f"sm_lag_{h}h"]
    day = [v for _, v in window(24)]
    six = window(6)
    out["sm_mean_6h"] = float(np.mean([v for _, v in six]))
    out["sm_mean_24h"], out["sm_min_24h"], out["sm_max_24h"] = float(np.mean(day)), min(day), max(day)
    hours_axis = [(t - six[0][0]).total_seconds() / 3600 for t, _ in six]
    out["sm_trend_6h"] = (float(np.polyfit(hours_axis, [v for _, v in six], 1)[0])
                          if len(six) > 1 else math.nan)
    ends = [parse_ts(e["end"]) for e in events if parse_ts(e["start"]) <= now]
    since = (now - max(ends)).total_seconds() / 3600 if ends else 240.0
    out["hours_since_irrigation"] = min(max(since, 0.0), 240.0)
    for feature, field in (("temp_mean_24h", "weather_temp"), ("radiation_mean_24h", "weather_radiation"),
                           ("rain_mean_24h", "weather_rain")):
        values = [float(r[fields[field]]) for t, r in rows
                  if t > now - timedelta(hours=24) and r.get(fields[field]) is not None]
        out[feature] = float(np.mean(values)) if values else math.nan
    for L in (24, 48, 72, 168):
        begin = now - timedelta(hours=L)
        out[f"water_day_lag{L}"] = litres_between(events, begin, begin + timedelta(hours=24))
    out["water_mean_days"] = float(np.mean([out[f"water_day_lag{L}"] for L in (24, 48, 72, 168)]))
    return check_features(out, fmap, names)


def check_features(values: dict[str, Any], fmap: dict[str, Any],
                   names: list[str]) -> tuple[dict[str, float], list[str]]:
    ordered: dict[str, float] = {}
    missing, imputed = [], []
    for name in names:
        v = values.get(name)
        try:
            number = math.nan if v is None else float(v)
        except (TypeError, ValueError) as e:
            raise FeatureError(f"Feature '{name}' is not a number.", [name]) from e
        if math.isinf(number):
            raise FeatureError(f"Feature '{name}' is infinite.", [name])
        if math.isnan(number):
            (imputed if name in fmap["optional"] else missing).append(name)
        ordered[name] = number
    if missing:
        raise FeatureError(f"Cannot build required feature(s): {', '.join(missing)}", missing)
    return ordered, imputed

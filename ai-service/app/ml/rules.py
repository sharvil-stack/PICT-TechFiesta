"""Rule-based soil-sensor safety net."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from app.ml.features import parse_ts

SEVERITY = {"OK": 0, "SUSPECT": 1, "FAILED": 2}


def worst(*labels: str) -> str:
    return max(labels, key=SEVERITY.__getitem__, default="OK")


def check_series(points: list[tuple[str, float | None]], now: datetime,
                 cfg: dict[str, Any]) -> tuple[str, list[dict[str, str]]]:
    interval = timedelta(minutes=cfg["expected_interval_minutes"])
    hits: list[dict[str, str]] = []

    def hit(rule: str, detail: str) -> None:
        if not any(h["rule"] == rule for h in hits):
            hits.append({"rule": rule, "severity": cfg["severity"][rule], "detail": detail})

    rows = sorted(((parse_ts(t), v) for t, v in points), key=lambda x: x[0])
    values = [(t, v) for t, v in rows if v is not None]
    if not values:
        hit("dropout", "No values received.")
    else:
        if now - values[-1][0] > interval * cfg["stale_intervals"]:
            hit("stale", f"Last value is {int((now - values[-1][0]).total_seconds() // 60)} minutes old.")
        lo, hi = cfg["range"]["min"], cfg["range"]["max"]
        if any(not lo <= v <= hi for _, v in values):
            hit("out_of_range", f"A value is outside {lo}-{hi}.")
        if len(values) < len(rows) or any(
                b[0] - a[0] > interval * cfg["dropout_intervals"] for a, b in zip(values, values[1:], strict=False)):
            hit("dropout", "Gaps or empty values in the readings.")
        jump = cfg["spike"]
        if any(b[0] - a[0] <= timedelta(minutes=jump["minutes"]) and abs(b[1] - a[1]) > jump["max_jump"]
               for a, b in zip(values, values[1:], strict=False)):
            hit("spike", f"Jump larger than {jump['max_jump']} within {jump['minutes']} minutes.")
        flat = cfg["flatline"]
        span = timedelta(hours=flat["hours"])
        recent = [v for t, v in values if t >= values[-1][0] - span]
        if values[-1][0] - values[0][0] >= span and max(recent) - min(recent) <= flat["max_change"]:
            hit("flatline", f"Almost no change for {flat['hours']} hours.")
    return worst("OK", *[h["severity"] for h in hits]), hits

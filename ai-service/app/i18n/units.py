"""Localised text helpers. Digits are kept here; the voice layer turns times into words."""
from __future__ import annotations

from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

LANGS = ("en", "hi", "mr")


@lru_cache
def load(name: str) -> dict[str, dict[str, str]]:
    return yaml.safe_load((Path(__file__).parent / f"{name}.yaml").read_text(encoding="utf-8"))


def msg(key: str, lang: str, **values: Any) -> str:
    return load("messages")[key][lang].format(**values)


def num(value: float) -> str:
    return str(int(value)) if float(value).is_integer() else f"{value:.1f}"


def duration(minutes: float, lang: str) -> str:
    h, m = divmod(int(round(minutes)), 60)
    hours = {"en": "hour" if h == 1 else "hours", "hi": "घंटे" if h != 1 else "घंटा", "mr": "तास"}[lang]
    mins = {"en": "minute" if m == 1 else "minutes", "hi": "मिनट", "mr": "मिनिटे"}[lang]
    parts = ([f"{h} {hours}"] if h else []) + ([f"{m} {mins}"] if m or not h else [])
    return " ".join(parts)


def litres(value: float) -> str:
    """Whole litres: farmers do not need decimals on a pump volume."""
    return num(int(round(float(value))))


def clock(iso: str, lang: str) -> str:
    t = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    h12 = t.hour % 12 or 12
    hm = f"{h12}:{t.minute:02d}" if t.minute else str(h12)
    if lang == "en":
        return f"{hm} {'am' if t.hour < 12 else 'pm'}"
    part = 0 if 4 <= t.hour < 12 else 1 if 12 <= t.hour < 17 else 2 if 17 <= t.hour < 20 else 3
    if lang == "hi":
        return f"{('सुबह', 'दोपहर', 'शाम', 'रात')[part]} {hm} बजे"
    return f"{('सकाळी', 'दुपारी', 'संध्याकाळी', 'रात्री')[part]} {hm} वाजता"


def reason(code: str, lang: str, facts: dict[str, Any] | None = None) -> str:
    table = load("reasons")
    facts = facts or {}
    rain = facts.get("forecastRainMm", facts.get("rainfallMm"))
    values = {"rain_mm": rain, "prob_pct": facts.get("rainProbabilityPct"),
              "moisture": facts.get("soilMoisturePct"), "et0": facts.get("et0Mm"),
              "litres": facts.get("requiredWaterLitres")}
    values = {k: (num(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v)
              for k, v in values.items()}
    template = table.get(code, table["GENERIC"])[lang]
    if code not in table:
        import logging
        logging.getLogger(__name__).warning("unknown reason code %s", code)
    if any("{" + k + "}" in template and v is None for k, v in values.items()):
        return table["GENERIC"][lang]
    return template.format(**values)

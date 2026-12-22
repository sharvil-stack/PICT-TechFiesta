"""Check that every number in a reply is supported by this turn's tool results.

Numbers are matched with their unit: "50 cubic metres" is not supported by a budgetPercent of 50.
Units are learnt from key names in the tool results (…M3, …VolumeL, …Minutes, …Mm, …Pct/Percent).
"""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import datetime
from typing import Any

from app.agent.intents import DIGITS

WORDS = {
    "en": "one two three four five six seven eight nine ten eleven twelve",
    "hi": "एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह",
    "mr": "एक दोन तीन चार पाच सहा सात आठ नऊ दहा अकरा बारा",
}
NUMBER_WORDS: dict[str, float] = {w: i + 1 for text in WORDS.values() for i, w in enumerate(text.split())}
NUMBER_WORDS.update({"पांच": 5, "half": 0.5, "आधा": 0.5, "अर्धा": 0.5})
UNIT_PREFIXES = [
    ("cubic", "m3"), ("घनमीटर", "m3"), ("litre", "l"), ("liter", "l"), ("लिटर", "l"), ("लीटर", "l"),
    ("minute", "min"), ("मिनि", "min"), ("मिनट", "min"), ("hour", "hr"), ("तास", "hr"), ("घंट", "hr"),
    ("millimet", "mm"), ("mm", "mm"), ("मिमी", "mm"), ("मिलीमीटर", "mm"), ("percent", "pct"),
    ("टक्के", "pct"), ("प्रतिशत", "pct"), ("o'clock", "clock"), ("pm", "clock"), ("am", "clock"),
    ("वाज", "clock"), ("बज", "clock"), ("day", "day"), ("दिव", "day"), ("दिन", "day"),
]
KEY_UNITS = [(re.compile(r"M3$"), "m3"), (re.compile(r"(?:Volume|\dh)L$"), "l"), (re.compile(r"Minutes$"), "min"),
             (re.compile(r"Mm$"), "mm"), (re.compile(r"(?:Pct|Percent)$"), "pct")]
SKIP_KEYS = {"modelVersion", "sha256", "actionId", "confirmationToken", "alternativeId", "trainedOn",
             "disclaimer", "alertId"}
ISO = re.compile(r"\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?([+-]\d{2}:\d{2}|Z)?)?")
NUMBER = re.compile(r"\d+(?:,\d{2,3})*(?:\.\d+)?")
TOKEN = re.compile(r"[a-z']+|[\u0900-\u097f]+|%")


class Facts:
    """Numbers found in tool results, grouped by what they measure."""

    def __init__(self) -> None:
        self.typed: dict[str, set[float]] = defaultdict(set)
        self.untyped: set[float] = set()
        self.clock: set[float] = set()  # parts of dates and times
        self.counts: set[float] = set()  # list lengths
        self.times: set[tuple[int, int]] = set()

    def derived(self, unit: str) -> set[float]:
        t = self.typed
        if unit == "m3":
            return t["m3"] | {x / 1000 for x in t["l"]}
        if unit == "l":
            return t["l"] | {x * 1000 for x in t["m3"]}
        if unit == "min":
            return t["min"] | {x % 60 for x in t["min"]}
        if unit == "hr":
            return {v for x in t["min"] for v in (x // 60, x / 60, round(x / 60), x / 60 // 0.5 * 0.5)}
        if unit == "pct":
            return t["pct"] | {x * 100 for x in self.fractions()}
        return t[unit]

    def fractions(self) -> set[float]:
        return {x for x in self.untyped if 0 < x <= 1}

    def supports(self, raw: str, value: float, unit: str | None) -> bool:
        if value == 0:
            return True
        if unit is None:
            pools = [self.untyped, self.clock, self.counts, *self.typed.values()]
            pools += [self.derived(u) for u in ("m3", "l", "hr", "pct")]
        elif unit == "clock":
            pools = [self.clock, self.untyped]
        elif unit == "day":
            pools = [self.untyped, self.counts]
        else:
            pools = [self.derived(unit), self.untyped]
        decimals = len(raw.split(".")[1]) if "." in raw else 0
        return any(round(x, decimals) == value or abs(x - value) < 1e-9 for pool in pools for x in pool)


def _collect(value: Any, facts: Facts, key: str = "") -> None:
    if isinstance(value, dict):
        for k, v in value.items():
            if k not in SKIP_KEYS:
                _collect(v, facts, k)
    elif isinstance(value, (list, tuple)):
        facts.counts.add(float(len(value)))
        for v in value:
            _collect(v, facts, key)
    elif isinstance(value, bool) or value is None:
        return
    elif isinstance(value, (int, float)):
        unit = next((u for pattern, u in KEY_UNITS if pattern.search(key)), None)
        (facts.typed[unit] if unit else facts.untyped).add(float(value))
    elif isinstance(value, str):
        for m in ISO.finditer(value):
            t = datetime.fromisoformat(m.group().replace("Z", "+00:00"))
            facts.clock.update((t.day, t.month, t.year))
            if "T" in m.group() or " " in m.group():
                facts.times.add((t.hour, t.minute))
                facts.clock.update((t.hour, t.hour % 12 or 12, *([t.minute] if t.minute else [])))
        rest = ISO.sub(" ", value).translate(DIGITS)
        facts.untyped.update(float(x.replace(",", "")) for x in NUMBER.findall(rest))


def collect(results: list[Any]) -> Facts:
    facts = Facts()
    _collect(results, facts)
    return facts


def _unit(word: str | None) -> str | None:
    if not word:
        return None
    return next((u for prefix, u in UNIT_PREFIXES if word.startswith(prefix)), None)


def extract_numbers(reply: str) -> list[tuple[str, float, str | None]]:
    """Return (text, value, unit) for digit numbers and for small number words before a unit."""
    text = reply.translate(DIGITS).lower()
    found: list[tuple[str, float, str | None]] = []
    for m in NUMBER.finditer(text):
        nxt = TOKEN.match(text, m.end() + (1 if text[m.end():m.end() + 1] == " " else 0))
        word = nxt.group() if nxt else None
        if word == "cubic" or word == "%":
            unit = "m3" if word == "cubic" else "pct"
        else:
            unit = _unit(word)
        found.append((m.group(), float(m.group().replace(",", "")), unit))
    tokens = TOKEN.findall(text)
    for word, nxt in zip(tokens, tokens[1:], strict=False):
        # A number word counts only before a unit, so "एक सेन्सर" (a sensor) is not a number.
        if word in NUMBER_WORDS and _unit(nxt):
            found.append((word, float(NUMBER_WORDS[word]), _unit(nxt)))
    return found


def check(reply: str, results: list[Any]) -> dict[str, Any]:
    facts = collect(results)
    text = reply.translate(DIGITS)
    violations: list[str] = []
    for m in re.finditer(r"\b(\d{1,2}):(\d{2})\b", text):
        h, minute = int(m.group(1)), int(m.group(2))
        if not any(minute == tm and h in (th, th % 12 or 12) for th, tm in facts.times):
            violations.append(f"time {m.group()} is not in the data")
    without_times = re.sub(r"\b\d{1,2}:\d{2}\b", " ", text)
    for raw, value, unit in extract_numbers(without_times):
        if not facts.supports(raw, value, unit):
            violations.append(f"number {raw}{' ' + unit if unit else ''} is not in the data")
    return {"ok": not violations, "violations": violations}

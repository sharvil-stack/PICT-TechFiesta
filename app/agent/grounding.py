"""Check that every number in a reply is supported by this turn's tool results."""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from app.agent.intents import DIGITS

WORDS = {
    "en": "one two three four five six seven eight nine ten eleven twelve",
    "hi": "एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह",
    "mr": "एक दोन तीन चार पाच सहा सात आठ नऊ दहा अकरा बारा",
}
NUMBER_WORDS = {w: i + 1 for text in WORDS.values() for i, w in enumerate(text.split())}
NUMBER_WORDS.update({"पांच": 5, "half": 0.5, "आधा": 0.5, "अर्धा": 0.5})
UNITS = ("hour", "minute", "litre", "liter", "cubic", "millimet", "percent", "day", "o'clock", "pm", "am",
         "तास", "मिनि", "मिनट", "घंट", "लिटर", "लीटर", "घनमीटर", "मिमी", "टक्के", "प्रतिशत", "दिव", "दिन",
         "वाज", "बज")
SKIP_KEYS = {"modelVersion", "sha256", "actionId", "confirmationToken", "alternativeId", "trainedOn",
             "disclaimer", "alertId"}
ISO = re.compile(r"\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?([+-]\d{2}:\d{2}|Z)?)?")
NUMBER = re.compile(r"\d+(?:,\d{2,3})*(?:\.\d+)?")


def _collect(value: Any, numbers: set[float], times: set[tuple[int, int]]) -> None:
    if isinstance(value, dict):
        for k, v in value.items():
            if k not in SKIP_KEYS:
                _collect(v, numbers, times)
    elif isinstance(value, (list, tuple)):
        numbers.add(len(value))
        for v in value:
            _collect(v, numbers, times)
    elif isinstance(value, bool) or value is None:
        return
    elif isinstance(value, (int, float)):
        numbers.add(float(value))
    elif isinstance(value, str):
        for m in ISO.finditer(value):
            t = datetime.fromisoformat(m.group().replace("Z", "+00:00"))
            numbers.update((t.day, t.month, t.year))
            if "T" in m.group() or " " in m.group():
                times.add((t.hour, t.minute))
                numbers.update((t.hour, t.hour % 12 or 12))
                if t.minute:
                    numbers.add(t.minute)
        rest = ISO.sub(" ", value).translate(DIGITS)
        numbers.update(float(x.replace(",", "")) for x in NUMBER.findall(rest))


def allowed_numbers(results: list[Any]) -> tuple[set[float], set[tuple[int, int]]]:
    numbers: set[float] = set()
    times: set[tuple[int, int]] = set()
    _collect(results, numbers, times)
    numbers.discard(0.0)
    derived = {0.0}
    for x in numbers:
        derived.update((x * 1000, x / 1000, x / 60))  # m3<->L, minutes->hours
        if x >= 60:
            derived.update((x // 60, x % 60))
        if 0 < x <= 1:
            derived.add(x * 100)
    return numbers | derived, times


def extract_numbers(reply: str) -> list[tuple[str, float]]:
    text = reply.translate(DIGITS).lower()
    found = [(m.group(), float(m.group().replace(",", ""))) for m in NUMBER.finditer(text)]
    tokens = re.findall(r"[a-z']+|[\u0900-\u097f]+", text)
    # A number word counts only before a unit, so "एक सेन्सर" (a sensor) is not a number.
    for word, nxt in zip(tokens, tokens[1:]):
        if word in NUMBER_WORDS and nxt.startswith(UNITS):
            found.append((word, float(NUMBER_WORDS[word])))
    return found


def check(reply: str, results: list[Any]) -> dict[str, Any]:
    numbers, times = allowed_numbers(results)
    text = reply.translate(DIGITS)
    violations: list[str] = []
    for m in re.finditer(r"\b(\d{1,2}):(\d{2})\b", text):
        h, minute = int(m.group(1)), int(m.group(2))
        if not any(minute == tm and h in (th, th % 12 or 12) for th, tm in times):
            violations.append(f"time {m.group()} is not in the data")
    text_without_times = re.sub(r"\b\d{1,2}:\d{2}\b", " ", text)
    for raw, value in extract_numbers(text_without_times):
        decimals = len(raw.split(".")[1]) if "." in raw else 0
        if not any(round(x, decimals) == value or abs(x - value) < 1e-9 for x in numbers):
            violations.append(f"number {raw} is not in the data")
    return {"ok": not violations, "violations": violations}

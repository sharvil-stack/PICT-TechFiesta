"""Fast paths (STOP, yes/no) and the deterministic keyword router used without an LLM."""
from __future__ import annotations

import re
import unicodedata

DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

# Conservative: the whole message must be one of these.
STOP = {"stop", "stop pump", "stop the pump", "stop it", "stop now", "stop water", "stop irrigation",
        "please stop", "band karo", "bandh karo", "pump band karo", "roko", "रोको", "रोक दो",
        "बंद करो", "पंप बंद करो", "पानी बंद करो", "बंद करें", "बंद करा", "पंप बंद करा", "पाणी बंद करा",
        "थांबवा", "पंप थांबवा", "पाणी थांबवा", "थांब"}
YES = {"yes", "yes please", "confirm", "ok", "okay", "हो", "होय", "हो करा", "हाँ", "हां", "जी हाँ", "haan", "ho"}
NO = {"no", "cancel", "no thanks", "नाही", "नको", "नहीं", "नही", "मत करो", "nahi", "nako"}

CROPS = {"sugarcane": ("cane", "sugarcane", "ऊस", "उस", "गन्ना", "गन्ने"),
         "onion": ("onion", "कांदा", "कांद्या", "प्याज"),
         "tomato": ("tomato", "टोमॅटो", "टमाटर")}


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text).lower().translate(DIGITS)
    return re.sub(r"\s+", " ", re.sub(r"[.!।,]+", " ", text)).strip()


def is_stop(text: str) -> bool:
    return "?" not in text and normalize(text) in STOP


def yes_no(text: str) -> bool | None:
    t = normalize(text)
    return True if t in YES else False if t in NO else None


def crop_in(text: str) -> str | None:
    t = normalize(text)
    for crop, words in CROPS.items():
        for w in words:
            pattern = rf"\b{w}\b" if w.isascii() else rf"(?<![\u0900-\u097f]){w}"
            if re.search(pattern, t):
                return crop
    return None


def _has(text: str, *words: str) -> bool:
    return any(re.search(rf"\b{w}", text) if w.isascii() else w in text for w in words)


GREETINGS = {"hi", "hello", "hey", "hii", "namaste", "namaskar", "नमस्ते", "नमस्कार", "हॅलो", "हेलो", "हाय",
             "good morning", "good evening", "good afternoon", "सुप्रभात"}


def is_greeting(text: str) -> bool:
    return normalize(text) in GREETINGS


def route(message: str) -> list[tuple[str, dict]]:
    """Return the tool calls for a message; an empty list means out of scope."""
    t = normalize(message)
    crop = crop_in(t)
    z: dict = {"zone": crop} if crop else {}
    number = re.search(r"\d+(?:\.\d+)?", t)
    n = float(number.group()) if number else None
    question = "?" in message or _has(t, "का ", "क्या", "when", "why", "is ")
    if _has(t, "report", "रिपोर्ट", "अहवाल"):
        return [("get_weekly_report", {})]
    if _has(t, "rain", "पाऊस", "पावस", "बारिश") and n is not None and _has(t, "mm", "मिमी", "millimet"):
        return [("report_rain", {"rainMm": n})]
    if _has(t, "what if", "half", "drops", "आधा", "आधे", "अर्ध", "निम्म", "percent", "%", "टक्के"):
        half = _has(t, "half", "आधा", "आधे", "अर्ध", "निम्म")
        return [("run_what_if", {"budgetPercent": 50 if half or n is None else n})]
    if _has(t, "why", "क्यों", "क्यूँ", "कशामुळे", "का बरं") or re.match(r"का(?![\u0900-\u097f])", t):
        return [("explain_recommendation", z)]
    if _has(t, "can't", "cannot", "won't be able", "won't manage", "swap", "another time", "जमणार नाही", "जमत नाही",
            "नहीं हो पाएगा", "नहीं कर पाऊंगा", "वेळ बदल", "समय बदल"):
        return [("propose_swap_turn", z)]
    if _has(t, "sensor", "सेन्सर", "सेंसर"):
        if not z and n is not None and n.is_integer():
            z = {"zone": str(int(n))}
        return [("get_alerts", {}), ("get_ml_estimate", {"model": "sensor_anomaly", **z})]
    if _has(t, "estimate", "predict", "अंदाज सांग", "अनुमान"):
        model = "water_demand" if _has(t, "demand", "how much water") else "soil_moisture"
        return [("get_ml_estimate", {"model": model, **z})]
    # "don't stop" / "when will it stop?" are questions about the pump, never a STOP.
    if _has(t, "stop", "थांब", "बंद") or _has(t, "running", "is the pump", "pump on", "चालू आहे", "चल रहा", "किती पाणी दिल", "कितना पानी दिया",
             "how much water has", "delivered"):
        return [("get_zone_status", z)]
    if _has(t, "start", "turn on", "चालू कर", "चालू करा", "शुरू कर") and not (question and n is None):
        return [("propose_start_irrigation", {**z, **({"durationMinutes": n} if n else {})})]
    if _has(t, "alert", "fault", "problem", "अडचण", "समस्या", "बिघाड"):
        return [("get_alerts", {})]
    if _has(t, "history", "last week", "yesterday", "काल ", "पिछले", "गेल्या"):
        return [("get_irrigation_history", z)]
    if _has(t, "budget", "water left", "शिल्लक", "बचा"):
        return [("get_water_budget", {})]
    if _has(t, "water", "irrigat", "पाणी", "पानी", "सिंचा", "pani", "paani", "plan", "tonight"):
        return [("get_today_plan", z)]
    return []

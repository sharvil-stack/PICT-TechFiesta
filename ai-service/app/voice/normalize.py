"""Make reply text speakable: no markdown, units spelled out, natural times."""
from __future__ import annotations

import re

HOURS = {
    "en": "twelve one two three four five six seven eight nine ten eleven".split(),
    "hi": "बारह एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह".split(),
    "mr": "बारा एक दोन तीन चार पाच सहा सात आठ नऊ दहा अकरा".split(),
}
PERIOD = {"en": ("in the morning", "in the afternoon", "in the evening", "at night"),
          "hi": ("सुबह", "दोपहर", "शाम", "रात"), "mr": ("सकाळी", "दुपारी", "संध्याकाळी", "रात्री")}
UNITS = {
    "en": {"m3": "cubic metres", "mm": "millimetres", "%": " percent", "L": "litres", "ha": "hectares"},
    "hi": {"m3": "घनमीटर", "mm": "मिलीमीटर", "मिमी": "मिलीमीटर", "%": " प्रतिशत", "L": "लीटर", "ha": "हेक्टेयर"},
    "mr": {"m3": "घनमीटर", "mm": "मिलीमीटर", "मिमी": "मिलीमीटर", "%": " टक्के", "L": "लिटर", "ha": "हेक्टर"},
}


def say_time(hour: int, minute: int, lang: str) -> str:
    part = 0 if 4 <= hour < 12 else 1 if 12 <= hour < 17 else 2 if 17 <= hour < 20 else 3
    word, period = HOURS[lang][hour % 12], PERIOD[lang][part]
    if lang == "en":
        return f"{word}{f' {minute:02d}' if minute else ''} {period}"
    if lang == "hi":
        return f"{period} {word} बजकर {minute} मिनट पर" if minute else f"{period} {word} बजे"
    return f"{period} {word} वाजून {minute} मिनिटांनी" if minute else f"{period} {word} वाजता"


def _to24(hour: int, marker: str) -> int:
    if marker in ("am", "सुबह", "सकाळी"):
        return hour % 12
    if marker in ("रात", "रात्री"):
        return hour % 12 + (12 if hour % 12 >= 8 else 0)  # 12-3 at night stays small
    return hour % 12 + 12


def normalize(text: str, lang: str) -> str:
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"[*_#`>|]+", " ", text)
    text = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]", "", text)

    def from_match(hour: str, minute: str | None, marker: str) -> str:
        return say_time(_to24(int(hour), marker), int(minute or 0), lang)

    text = re.sub(r"\b(\d{1,2})(?::(\d{2}))? ?(am|pm)\b", lambda m: from_match(m[1], m[2], m[3]), text)
    text = re.sub(r"(सुबह|दोपहर|शाम|रात) (\d{1,2})(?::(\d{2}))? बजे", lambda m: from_match(m[2], m[3], m[1]), text)
    text = re.sub(r"(सकाळी|दुपारी|संध्याकाळी|रात्री) (\d{1,2})(?::(\d{2}))? वाजता",
                  lambda m: from_match(m[2], m[3], m[1]), text)
    text = re.sub(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", lambda m: say_time(int(m[1]), int(m[2]), lang), text)
    text = re.sub(r"(वाजता|बजे)\s+\1", r"\1", text)  # "22:00 वाजता" must not be said twice
    text = text.replace("m³", "m3")
    for unit, words in UNITS[lang].items():
        if unit == "%":
            text = text.replace("%", words)
        else:
            text = re.sub(rf"(?<=\d)\s*{unit}(?![A-Za-z\u0900-\u097f])", f" {words}", text)
    text = re.sub(r"\b(\d+)\.0\b", r"\1", text)
    return re.sub(r"\s+", " ", text).strip()

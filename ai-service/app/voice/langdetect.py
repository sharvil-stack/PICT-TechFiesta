"""Light mr/hi/en detector. Marathi and Hindi share a script, so ambiguity stays sticky."""
from __future__ import annotations

import re

MR = ("आहे", "नाही", "काय", "पाणी", "करा", "झाल", "सांग", "मला", "किती", "आज रात्री", "होय", "थांब",
      "उसाला", "द्याय", "आला", "पाऊस", "पडला", "चालू आहे", "दिलं")
HI = ("है", "नहीं", "क्या", "पानी", "करो", "करें", "मुझे", "कितना", "हुई", "बारिश", "क्यों", "बंद करो",
      "गन्ने", "दोपहर", "हाँ", "रहा")
EN_HINGLISH_HI = ("band karo", "paani", "kya ", "nahi")


def detect(text: str) -> str | None:
    """Return 'mr', 'hi', 'en' or None when unsure."""
    letters = [c for c in text if c.isalpha() or "\u0900" <= c <= "\u097f"]
    if not letters:
        return None
    devanagari = sum("\u0900" <= c <= "\u097f" for c in letters) / len(letters)
    if devanagari < 0.3:
        words = re.findall(r"[a-z]+", text.lower())
        return "en" if len(words) >= 2 and not any(w in text.lower() for w in EN_HINGLISH_HI) else None
    mr, hi = sum(w in text for w in MR), sum(w in text for w in HI)
    if "ळ" in text:
        mr += 2
    return None if mr == hi else ("mr" if mr > hi else "hi")

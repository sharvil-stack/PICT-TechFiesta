"""Claims the reply may not make: delivery without measurement, actions without confirmation."""
from __future__ import annotations

import re
from typing import Any

DELIVERED = ("delivered", "has been watered", "watering is complete", "completed", "पाणी दिले गेले",
             "पाणी पोहोचले", "पाणी देणे पूर्ण", "पानी दे दिया", "पानी पहुँच", "सिंचाई पूरी")
NEGATIONS = ("not ", "नाही", "नहीं")
ACTED = ("i have started", "i've started", "pump has started", "i have swapped", "चालू केले आहे",
         "चालू कर दिया", "बदल दिया", "पाळी बदलली")


def check_claims(reply: str, results: list[tuple[str, dict[str, Any]]]) -> list[str]:
    text = reply.lower()
    sentences = re.split(r"(?<=[.!?।])\s+", text)
    measured = any(name == "get_zone_status" and r.get("state") in ("COMPLETED", "DELIVERY_MEASURED")
                   and (r.get("deliveredVolumeL") or 0) > 0 for name, r in results)
    out = []
    if not measured and any(any(w in s for w in DELIVERED) and not any(n in s for n in NEGATIONS)
                            for s in sentences):
        out.append("claims water was delivered without a completed, measured run")
    if any(w in text for w in ACTED):
        out.append("claims an action happened before confirmation")
    return out

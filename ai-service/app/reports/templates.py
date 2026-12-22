"""Template weekly report used without an LLM or when the LLM's report fails validation."""
from __future__ import annotations

from datetime import date
from typing import Any

from app.i18n.units import num

MONTHS = {
    "en": "January February March April May June July August September October November December".split(),
    "hi": "जनवरी फ़रवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split(),
    "mr": "जानेवारी फेब्रुवारी मार्च एप्रिल मे जून जुलै ऑगस्ट सप्टेंबर ऑक्टोबर नोव्हेंबर डिसेंबर".split(),
}

T = {
    "en": {
        "narrative": "Week from {week}: {water} cubic metres of water used, {rain} mm rain, {events} irrigation runs and {alerts} alerts.",
        "demo": "This is based on demo data.",
        "sensor": "Check the sensor that reported a problem.",
        "stress": "{name} had water stress on {days} day(s); do not miss its turn.",
        "general": ["Check drip lines and valves for leaks.", "Look at the plan each evening before the power window.",
                    "Report rain on your field so the plan stays correct."],
    },
    "hi": {
        "narrative": "{week} से शुरू हफ़्ता: {water} घनमीटर पानी, {rain} मिमी बारिश, {events} बार सिंचाई और {alerts} चेतावनियाँ।",
        "demo": "यह डेमो डेटा पर आधारित है।",
        "sensor": "जिस सेंसर में दिक्कत दिखी, उसे जाँचें।",
        "stress": "{name} को {days} दिन पानी की कमी रही; उसकी बारी न छोड़ें।",
        "general": ["ड्रिप लाइन और वाल्व में रिसाव जाँचें।", "हर शाम बिजली आने से पहले योजना देखें।",
                    "खेत में बारिश हो तो बताएँ।"],
    },
    "mr": {
        "narrative": "{week} पासूनचा आठवडा: {water} घनमीटर पाणी, {rain} मिमी पाऊस, {events} वेळा पाणी आणि {alerts} सूचना.",
        "demo": "हे डेमो माहितीवर आधारित आहे.",
        "sensor": "ज्या सेन्सरमध्ये अडचण दिसली तो तपासा.",
        "stress": "{name} ला {days} दिवस पाण्याचा ताण होता; त्याची पाळी चुकवू नका.",
        "general": ["ठिबक नळ्या आणि व्हॉल्व्हमध्ये गळती तपासा.", "रोज संध्याकाळी वीज येण्याआधी योजना पाहा.",
                    "शेतात पाऊस पडला तर कळवा."],
    },
}


def spoken_date(iso: str, lang: str) -> str:
    day = date.fromisoformat(iso)
    return f"{day.day} {MONTHS[lang][day.month - 1]}"


def build(stats: dict[str, Any], lang: str) -> tuple[str, list[str]]:
    t = T[lang]
    narrative = t["narrative"].format(
        week=spoken_date(stats["weekStart"], lang), water=num(stats["waterUsedM3"]), rain=num(stats.get("rainMm", 0)),
        events=stats.get("irrigationEvents", 0), alerts=stats.get("alerts", 0))
    if stats.get("dataProvenance") == "synthetic":
        narrative += " " + t["demo"]
    advice = [t["sensor"]] if stats.get("sensorIncidents") else []
    advice += [t["stress"].format(name=z["name"], days=z["stressDays"])
               for z in stats.get("zones", []) if z.get("stressDays")][:2]
    advice += t["general"][: max(0, 3 - len(advice))]
    return narrative, advice[:5]

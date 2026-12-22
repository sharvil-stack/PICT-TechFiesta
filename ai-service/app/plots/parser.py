"""Turns what a farmer says ("mere paas tamatar ka 21 acre hai") into a plot, one answer at a time.

Deterministic on purpose: the same sentence always gives the same plot, it works offline, and every default it
assumes is listed in `assumed` so the review card can say so. The assistant asks only what is still missing.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any

ACRE_M2 = 4046.8564224
UNIT_M2 = {"acre": ACRE_M2, "guntha": ACRE_M2 / 40, "hectare": 10000.0, "m2": 1.0, "ft2": 0.09290304}
MIN_M2, MAX_M2 = 10.0, 5_000_000.0
ORDER = ["crop", "area", "soil", "stage", "method"]
REQUIRED = {"crop", "area"}


def norm(text: str) -> str:
    """Lower-case, ASCII digits, one spelling for the Devanagari variants Whisper mixes."""
    t = unicodedata.normalize("NFC", text).lower().translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    t = t.replace("ँ", "ं").replace("ॅ", "े").replace("ॉ", "ो").replace("²", "2").replace("’", "'")
    t = re.sub(r"(?<=\d),(?=\d{3})", "", t)
    return t


def tokens(text: str) -> list[str]:
    return re.findall(r"[\u0900-\u097f]+|[a-z]+\d?|\d+(?:\.\d+)?", norm(text))


def _words(spec: str, start: int = 1) -> dict[str, float]:
    return {norm(w): float(i + start) for i, w in enumerate(spec.split())}


NUM_WORDS: dict[str, float] = {}
NUM_WORDS.update(_words("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
                        "seventeen eighteen nineteen twenty"))
NUM_WORDS.update({"thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100})
NUM_WORDS.update(_words("एक दो तीन चार पांच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस इक्कीस बाईस "
                        "तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस"))
NUM_WORDS.update(_words("एक दोन तीन चार पाच सहा सात आठ नऊ दहा अकरा बारा तेरा चौदा पंधरा सोळा सतरा अठरा एकोणीस वीस एकवीस बावीस "
                        "तेवीस चोवीस पंचवीस सव्वीस सत्तावीस अठ्ठावीस एकोणतीस तीस"))
NUM_WORDS.update({norm(k): v for k, v in {"पाँच": 5, "छः": 6, "चालीस": 40, "चाळीस": 40, "पचास": 50, "पन्नास": 50, "साठ": 60,
                                          "सौ": 100, "शंभर": 100, "सत्तर": 70, "अस्सी": 80, "नब्बे": 90}.items()})
NUM_WORDS.update(_words("ek do teen char paanch panch chhe saat aath nau das gyarah barah terah chaudah pandrah solah satrah "
                        "atharah unnis bees ikkis baais teis chaubis pachchis"))
NUM_WORDS.update({"don": 2, "pach": 5, "saha": 6, "nau": 9, "daha": 10, "pandhra": 15, "vees": 20, "tees": 30, "chalis": 40,
                  "pachas": 50, "pannas": 50, "ikkees": 21})
FRACTION = {norm("डेढ़"): 1.5, norm("दीड"): 1.5, "dedh": 1.5, "deed": 1.5, norm("ढाई"): 2.5, norm("अडीच"): 2.5, "dhai": 2.5,
            "adich": 2.5, norm("अर्धा"): 0.5, norm("आधा"): 0.5, "aadha": 0.5, "adha": 0.5, "half": 0.5}
PLUS_HALF = {norm(x) for x in ("साडे", "साढ़े", "साढे", "sade", "saadhe", "sadhe")}
PLUS_QUARTER = {norm("सवा"), "sava", "savva"}
MINUS_QUARTER = {norm(x) for x in ("पौने", "पावणे", "paune", "pavne")}

UNITS: dict[str, str] = {}
for unit, words in {
    "acre": "acre acres ekar ekad एकर एकड़ एकड",
    "guntha": "guntha gunthas gunta gunte guntas गुंठा गुंठे गुंठ गुण्ठा गुंठ्यात",
    "hectare": "hectare hectares ha hectar hektar हेक्टर हेक्टेयर हेक्टेअर हेक्टर्स",
    "bigha": "bigha bighe बीघा बिघा बीघे",
}.items():
    for w in words.split():
        UNITS[norm(w)] = unit
SQ, METER, FEET = {norm("sq"), "square", norm("वर्ग")}, {"m", "meter", "metre", "meters", "metres", "mtr", norm("मीटर")}, \
    {"ft", "feet", "foot", "sqft", norm("फुट"), norm("फूट")}

CROPS: dict[str, str] = {}
for crop, words in {
    "Tomato": "tomato tomatoes tamatar tamater टमाटर टोमॅटो टोमेटो टोमाटो टमाटो",
    "Onion": "onion onions pyaz pyaaz pyaj kanda kande प्याज कांदा कांदे कांद्या कांद्याचा",
    "Sugarcane": "sugarcane sugar-cane ganna gannа uus ऊस गन्ना गन्ने",
    "Wheat": "wheat gehu gehun gahu गेहूं गेहू गहू गव्हाची गव्हा",
    "Maize": "maize corn makka maka मक्का मका मकई",
    "Cotton": "cotton kapas kapus कपास कापूस",
    "Soybean": "soybean soyabean soya सोयाबीन सोयाबिन सोया",
    "Grapes": "grapes grape angur draksh अंगूर द्राक्ष द्राक्षे",
    "Chickpea": "chickpea chickpeas chana harbhara gram चना हरभरा",
    "Blueberry": "blueberry blueberries ब्लूबेरी",
    "Zucchini": "zucchini ज़ुकीनी",
}.items():
    for w in words.split():
        CROPS[norm(w)] = crop

SOILS: dict[str, str] = {}
for soil, words in {
    "CLAY": "black kali kala kaali काली काळी काला regur chikni chikna clay चिकनी चिकणी चिकन",
    "SANDY_LOAM": "red lal laal लाल murum मुरूम मुरुम",
    "SAND": "sandy sand reti retili रेतीली रेती वाळू वालुकामय वाळूमिश्रित",
    "LOAM": "loam loamy domat दोमट बलुई",
    "SILT_LOAM": "silt gaad gad गाळ गाद",
    "CLAY_LOAM": "claey-loam",
}.items():
    for w in words.split():
        SOILS[norm(w)] = soil

STAGES: dict[str, str] = {}
for stage, words in {
    "INITIAL": "new fresh sown planted planting nukatich naya nayi sowing नुकतीच नई नया बुवाई बुआई लागवड लावली लगाया लगाई",
    "DEVELOPMENT": "growing grow growth vadh badh badhna बढ़ बढ़वार वाढ वाढतेय वाढत बढ़ रहा",
    "MID_SEASON": "flower flowering flowers fruit fruiting phool phul फूल फुलोरा फळ फल फुल फलों",
    "LATE_SEASON": "harvest harvesting ripe ripening ready katai kadhni कटाई काढणी पक पकने पक्व कापणी तोड़ाई",
}.items():
    for w in words.split():
        STAGES[norm(w)] = stage

METHODS: dict[str, tuple[str, float]] = {}
for method, eff, words in (("drip", 0.9, "drip dripping tibak thibak ड्रिप ठिबक"),
                           ("sprinkler", 0.75, "sprinkler sprinklers fuvara tushar स्प्रिंकलर फव्वारा तुषार"),
                           ("flood", 0.6, "flood flooding furrow pat paat नहर पाट पाटपाणी खुला")):
    for w in words.split():
        METHODS[norm(w)] = (method, eff)

SKIP = [norm(x) for x in ("dont know", "don't know", "do not know", "not sure", "skip", "no idea", "pata nahi", "पता नहीं", "नहीं पता",
                          "पता नही", "माहीत नाही", "माहित नाही", "मला माहीत नाही", "छोड़ो", "सोडा", "kuch bhi", "कुछ भी", "any", "default", "जो भी")]
YES = {norm(x) for x in ("yes", "yeah", "yep", "ok", "okay", "confirm", "correct", "right", "sure", "haan", "han", "haa", "ji",
                         "हाँ", "हां", "हा", "जी", "ठीक", "सही", "होय", "बरोबर", "करा", "कर", "करो", "theek", "thik", "sahi", "barobar")}
NO = {norm(x) for x in ("no", "nope", "wrong", "nahi", "nahin", "नहीं", "नही", "नाही", "गलत", "चूक", "नको", "change", "badlo", "बदलो", "बदला")}
RESTART = [norm(x) for x in ("start over", "reset", "clear", "from the start", "फिर से", "दोबारा", "पुन्हा सुरू", "पुन्हा सुरुवात", "सुरू से", "नए सिरे")]
CANCEL = [norm(x) for x in ("cancel", "never mind", "nevermind", "close", "रद्द", "रद्द करा", "रद्द करो", "बंद करो", "बंद करा", "rehne do", "रहने दो", "राहू दे")]

SOIL_NAME = {"en": {"CLAY": "black or clay soil", "SANDY_LOAM": "red sandy-loam soil", "SAND": "sandy soil", "LOAM": "loam soil",
                    "SILT_LOAM": "silt-loam soil", "CLAY_LOAM": "clay-loam soil"},
             "hi": {"CLAY": "काली या चिकनी मिट्टी", "SANDY_LOAM": "लाल मिट्टी", "SAND": "रेतीली मिट्टी", "LOAM": "दोमट मिट्टी",
                    "SILT_LOAM": "गाद वाली दोमट मिट्टी", "CLAY_LOAM": "चिकनी दोमट मिट्टी"},
             "mr": {"CLAY": "काळी किंवा चिकण माती", "SANDY_LOAM": "लाल माती", "SAND": "वाळूमिश्रित माती", "LOAM": "पोयटा माती",
                    "SILT_LOAM": "गाळाची पोयटा माती", "CLAY_LOAM": "चिकण पोयटा माती"}}
STAGE_NAME = {"en": {"INITIAL": "just planted", "DEVELOPMENT": "growing", "MID_SEASON": "flowering or fruiting", "LATE_SEASON": "nearly ready to harvest"},
              "hi": {"INITIAL": "नई बुवाई", "DEVELOPMENT": "बढ़वार", "MID_SEASON": "फूल या फल", "LATE_SEASON": "कटाई के करीब"},
              "mr": {"INITIAL": "नुकतीच लावणी", "DEVELOPMENT": "वाढीची अवस्था", "MID_SEASON": "फुलोरा किंवा फळधारणा", "LATE_SEASON": "काढणीच्या जवळ"}}
METHOD_NAME = {"en": {"drip": "drip", "sprinkler": "sprinkler", "flood": "flood irrigation"},
               "hi": {"drip": "ड्रिप", "sprinkler": "फव्वारा", "flood": "नहर या पाट से"},
               "mr": {"drip": "ठिबक", "sprinkler": "तुषार", "flood": "पाटाने"}}
UNIT_NAME = {"en": {"acre": "acre", "guntha": "guntha", "hectare": "hectare", "m2": "square metres", "ft2": "square feet"},
             "hi": {"acre": "एकड़", "guntha": "गुंठा", "hectare": "हेक्टेयर", "m2": "वर्ग मीटर", "ft2": "वर्ग फुट"},
             "mr": {"acre": "एकर", "guntha": "गुंठे", "hectare": "हेक्टर", "m2": "चौरस मीटर", "ft2": "चौरस फूट"}}
CROP_NAME = {"hi": {"Tomato": "टमाटर", "Onion": "प्याज़", "Sugarcane": "गन्ना", "Wheat": "गेहूँ", "Maize": "मक्का", "Cotton": "कपास",
                    "Soybean": "सोयाबीन", "Grapes": "अंगूर", "Chickpea": "चना", "Blueberry": "ब्लूबेरी", "Zucchini": "ज़ुकीनी"},
             "mr": {"Tomato": "टोमॅटो", "Onion": "कांदा", "Sugarcane": "ऊस", "Wheat": "गहू", "Maize": "मका", "Cotton": "कापूस",
                    "Soybean": "सोयाबीन", "Grapes": "द्राक्षे", "Chickpea": "हरभरा", "Blueberry": "ब्लूबेरी", "Zucchini": "झुकिनी"}}

Q = {
    "crop": {"en": "Which crop is in this plot? For example tomato, onion or sugarcane.",
             "hi": "इस खेत में कौन सी फ़सल है? जैसे टमाटर, प्याज़ या गन्ना।",
             "mr": "या प्लॉटमध्ये कोणते पीक आहे? उदा. टोमॅटो, कांदा किंवा ऊस."},
    "area": {"en": "How big is the plot? Say it in acres, guntha or hectares.",
             "hi": "खेत कितना बड़ा है? एकड़, गुंठा या हेक्टेयर में बताइए।",
             "mr": "प्लॉट किती मोठा आहे? एकर, गुंठे किंवा हेक्टरमध्ये सांगा."},
    "area_unit": {"en": "Is {v} in acres, guntha or hectares?", "hi": "क्या {v} एकड़, गुंठा या हेक्टेयर है?", "mr": "{v} एकर, गुंठे की हेक्टर?"},
    "soil": {"en": "What is the soil like? Black, red, sandy or loam? You can also say I don't know.",
             "hi": "मिट्टी कैसी है? काली, लाल, रेतीली या दोमट? आप पता नहीं भी कह सकते हैं।",
             "mr": "माती कशी आहे? काळी, लाल, वाळूमिश्रित की पोयटा? माहीत नाही असेही सांगू शकता."},
    "stage": {"en": "How far along is the crop? Just planted, growing, flowering, or nearly ready to harvest?",
              "hi": "फ़सल किस अवस्था में है? नई बुवाई, बढ़वार, फूल या फल, या कटाई के करीब?",
              "mr": "पीक कोणत्या अवस्थेत आहे? नुकतीच लावणी, वाढ, फुलोरा की काढणीच्या जवळ?"},
    "method": {"en": "How do you water it: drip, sprinkler or flooding?",
               "hi": "सिंचाई कैसे करते हैं: ड्रिप, फव्वारा या पाट से?",
               "mr": "पाणी कसे देता: ठिबक, तुषार की पाटाने?"},
    "confirm": {"en": "Shall I create this plot? Say yes, or tell me what to change.",
                "hi": "क्या मैं यह खेत बना दूँ? हाँ बोलिए, या बताइए क्या बदलना है।",
                "mr": "हा प्लॉट तयार करू का? हो म्हणा, किंवा काय बदलायचे ते सांगा."},
    "change": {"en": "What should I change? You can say the crop, size, soil, stage or how you water.",
               "hi": "क्या बदलना है? फ़सल, आकार, मिट्टी, अवस्था या सिंचाई का तरीका बताइए।",
               "mr": "काय बदलायचे? पीक, आकार, माती, अवस्था किंवा सिंचनाची पद्धत सांगा."},
    "sorry": {"en": "Sorry, I did not catch that.", "hi": "माफ़ कीजिए, समझ नहीं आया।", "mr": "माफ करा, समजले नाही."},
    "got": {"en": "Got it: {x}.", "hi": "ठीक है: {x}।", "mr": "समजले: {x}."},
    "bigha": {"en": "Bigha is different in every state. Please say the size in acres, guntha or hectares.",
              "hi": "बीघा हर राज्य में अलग होता है। कृपया एकड़, गुंठा या हेक्टेयर में बताइए।",
              "mr": "बिघा प्रत्येक राज्यात वेगळा असतो. कृपया एकर, गुंठे किंवा हेक्टरमध्ये सांगा."},
    "big": {"en": "That looks too large or too small for one plot. Please say the size again.",
            "hi": "यह एक खेत के लिए बहुत बड़ा या बहुत छोटा लगता है। कृपया आकार फिर बताइए।",
            "mr": "एका प्लॉटसाठी हे खूप मोठे किंवा खूप लहान वाटते. कृपया आकार पुन्हा सांगा."},
    "nocrop": {"en": "I do not have {c} in the crop list yet.", "hi": "फ़सल सूची में अभी {c} नहीं है।", "mr": "पीक यादीत अजून {c} नाही."},
    "cancelled": {"en": "Okay, cancelled.", "hi": "ठीक है, रद्द किया।", "mr": "ठीक आहे, रद्द केले."},
    "restart": {"en": "Starting again.", "hi": "फिर से शुरू करते हैं।", "mr": "पुन्हा सुरू करूया."},
    "summary": {"en": "{crop}, {area}{rest}.", "hi": "{crop}, {area}{rest}।", "mr": "{crop}, {area}{rest}."},
}


def _t(key: str, lang: str, **v: Any) -> str:
    return Q[key].get(lang, Q[key]["en"]).format(**v)


def empty_draft() -> dict[str, Any]:
    return {"name": None, "crop": None, "areaM2": None, "areaInput": None, "soilType": None, "growthStage": None,
            "method": None, "skipped": []}


def read_number(tok: list[str], i: int) -> tuple[float, int] | None:
    if i >= len(tok):
        return None
    t = tok[i]
    if re.fullmatch(r"\d+(?:\.\d+)?", t):
        return float(t), 1
    if t in FRACTION:
        return FRACTION[t], 1
    for group, delta in ((PLUS_HALF, 0.5), (PLUS_QUARTER, 0.25), (MINUS_QUARTER, -0.25)):
        if t in group:
            inner = read_number(tok, i + 1)
            return (inner[0] + delta, inner[1] + 1) if inner else None
    if t in NUM_WORDS:
        value = NUM_WORDS[t]
        if value in (20, 30, 40, 50, 60, 70, 80, 90) and i + 1 < len(tok) and tok[i + 1] in NUM_WORDS and NUM_WORDS[tok[i + 1]] < 10 \
                and t.isascii():  # "twenty one"
            return value + NUM_WORDS[tok[i + 1]], 2
        return value, 1
    return None


def extract_area(text: str) -> tuple[list[tuple[float, str]], float | None, str | None]:
    """Return ([(value, unit)...], bare number without a unit, unit without a number)."""
    tok = tokens(text)
    found: list[tuple[float, str]] = []
    bare: float | None = None
    unit_only: str | None = None
    i = 0
    while i < len(tok):
        num = read_number(tok, i)
        if num:
            value, used = num
            j = i + used
            unit = None
            if j < len(tok) and tok[j] in UNITS:
                unit, step = UNITS[tok[j]], 1
            elif j + 1 < len(tok) and tok[j] in SQ and tok[j + 1] in METER:
                unit, step = "m2", 2
            elif j + 1 < len(tok) and tok[j] in SQ and tok[j + 1] in FEET:
                unit, step = "ft2", 2
            elif j < len(tok) and tok[j] in ("m2", "sqm", "sqft"):
                unit, step = ("ft2" if tok[j] == "sqft" else "m2"), 1
            elif j < len(tok) and tok[j] in FEET and i > 0 and tok[i - 1] in SQ:
                unit, step = "ft2", 1
            if unit:
                found.append((value, unit))
                i = j + step
                continue
            if tok[i].replace(".", "").isdigit() or tok[i] in NUM_WORDS or tok[i] in FRACTION:
                bare = value if bare is None else bare
            i += used
            continue
        if tok[i] in UNITS and not found:
            unit_only = UNITS[tok[i]]
        i += 1
    return found, bare, unit_only


def find_one(text: str, table: dict[str, Any]) -> Any | None:
    """First table entry found in the text. Latin words must match whole, Devanagari words by prefix."""
    for t in tokens(text):
        if t in table:
            return table[t]
        if not t.isascii() and len(t) >= 2:
            for key, value in table.items():
                if not key.isascii() and len(key) >= 2 and t.startswith(key):
                    return value
    return None


def has_phrase(text: str, phrases: list[str]) -> bool:
    t = " " + " ".join(tokens(text)) + " "
    raw = " " + norm(text) + " "
    return any((" " + p + " ") in t or (" " + p + " ") in raw for p in phrases)


def _label_area(inp: dict[str, Any] | None, lang: str) -> str:
    if not inp or inp.get("unit") is None:
        return ""
    v = inp["value"]
    shown = int(v) if float(v).is_integer() else round(v, 2)
    name = UNIT_NAME[lang][inp["unit"]]
    if lang == "en" and shown != 1 and inp["unit"] in ("acre", "hectare"):
        name += "s"
    return f"{shown} {name}"


def _crop_label(crop: str, lang: str) -> str:
    return CROP_NAME.get(lang, {}).get(crop, crop)


def root_depth(max_root: float, stage: str) -> float:
    factor = {"INITIAL": 0.35, "DEVELOPMENT": 0.6, "MID_SEASON": 1.0, "LATE_SEASON": 1.0}[stage]
    return max(0.2, round(max_root * factor / 0.05) * 0.05) if max_root else 0.5


def zone_payload(d: dict[str, Any], catalogue: list[dict[str, Any]], existing: list[str]) -> dict[str, Any]:
    """The values to send to the core, with defaults filled in (soil LOAM, stage DEVELOPMENT, efficiency 0.8)."""
    stage = d.get("growthStage") or "DEVELOPMENT"
    eff = METHODS_BY_NAME.get(d.get("method"), 0.8)
    crop = next((c for c in catalogue if c["name"].lower() == str(d.get("crop") or "").lower()), None)
    base = f"{d['crop']} plot" if d.get("crop") else "Plot"
    name, n = d.get("name") or base, 1
    taken = {x.lower() for x in existing}
    while name.lower() in taken:
        n += 1
        name = f"{base} {n}"
    return {"name": name, "areaM2": round(d["areaM2"], 2) if d.get("areaM2") else None, "crop": d.get("crop"),
            "soilType": d.get("soilType") or "LOAM", "growthStage": stage,
            "rootDepthM": round(root_depth(float(crop["maxRootDepthM"]) if crop else 0.5, stage), 2),
            "irrigationEfficiency": eff}


METHODS_BY_NAME = {name: eff for name, eff in METHODS.values()}


def parse(text: str, lang: str, draft: dict[str, Any] | None, asking: str | None,
          catalogue: list[dict[str, Any]], existing: list[str] | None = None) -> dict[str, Any]:
    """One turn of the plot conversation. `asking` is the field the last question was about."""
    d = {**empty_draft(), **(draft or {})}
    d["skipped"] = list(d.get("skipped") or [])
    changed: list[str] = []
    warnings: list[str] = []
    intent = "provide"
    names = {c["name"].lower(): c["name"] for c in catalogue}

    if has_phrase(text, CANCEL) and len(tokens(text)) <= 4:
        return _out(d, lang, "cancel", [], [], catalogue, existing or [], ack=_t("cancelled", lang), asking=None)
    if has_phrase(text, RESTART):
        d = empty_draft()
        return _out(d, lang, "restart", [], [], catalogue, existing or [], ack=_t("restart", lang), asking=None)

    words = set(tokens(text))
    if asking == "confirm":
        corrections = _extract(text, d, names, changed, warnings, lang, asking)
        if not corrections and (words & YES) and not (words & NO):
            return _out(d, lang, "confirm", [], [], catalogue, existing or [], ack="", asking="confirm")
        if not changed and (words & NO):
            return _out(d, lang, "deny", [], [], catalogue, existing or [], ack="", asking="change")
    else:
        _extract(text, d, names, changed, warnings, lang, asking)

    # "I don't know" on the optional field we just asked about
    if not changed and asking in ("soil", "stage", "method") and has_phrase(text, SKIP):
        d["skipped"].append(asking)
        intent = "skip"
        changed.append(asking)
    if not changed and not warnings:
        intent = "unclear"
    return _out(d, lang, intent, changed, warnings, catalogue, existing or [], ack=None, asking=None,
                asked_before=asking)


def _extract(text: str, d: dict[str, Any], names: dict[str, str], changed: list[str], warnings: list[str],
             lang: str, asking: str | None) -> bool:
    crop = find_one(text, CROPS)
    if crop:
        if crop.lower() in names:
            if d["crop"] != names[crop.lower()]:
                d["crop"] = names[crop.lower()]
            changed.append("crop")
        else:
            warnings.append(_t("nocrop", lang, c=_crop_label(crop, lang)))
    found, bare, unit_only = extract_area(text)
    if found:
        total = sum(v * UNIT_M2[u] for v, u in found if u in UNIT_M2)
        if any(u == "bigha" for _, u in found) and not total:
            warnings.append(_t("bigha", lang))
        elif not MIN_M2 <= total <= MAX_M2:
            warnings.append(_t("big", lang))
        else:
            d["areaM2"] = round(total, 2)
            first_v, first_u = max(found, key=lambda x: x[0] * UNIT_M2.get(x[1], 0))
            d["areaInput"] = {"value": first_v, "unit": first_u} if len(found) == 1 else \
                {"value": round(total / UNIT_M2["acre"], 2), "unit": "acre"}
            changed.append("area")
    elif unit_only == "bigha" and not d["areaM2"]:
        warnings.append(_t("bigha", lang))
    elif unit_only and d.get("areaInput") and d["areaInput"].get("unit") is None:
        v = d["areaInput"]["value"]
        d["areaM2"], d["areaInput"] = round(v * UNIT_M2[unit_only], 2), {"value": v, "unit": unit_only}
        changed.append("area")
    elif bare is not None and (asking == "area" or not d["areaM2"]) and not changed and asking not in ("soil", "stage", "method"):
        d["areaInput"] = {"value": bare, "unit": None}
        changed.append("area_unit")
    soil = find_one(text, SOILS)
    if soil:
        keyword = {norm(k) for k in ("soil", "mitti", "mati", "माती", "मिट्टी", "मिट्टी")} & set(tokens(text))
        if asking in ("soil", "confirm", "change") or keyword:  # "red" alone could be "red onion"
            d["soilType"] = soil
            changed.append("soil")
    stage = find_one(text, STAGES)
    if stage and asking in ("stage", "confirm", "change", None):
        d["growthStage"] = stage
        changed.append("stage")
    method = find_one(text, METHODS)
    if method:
        d["method"] = method[0]
        changed.append("method")
    for f, key in (("soil", "soil"), ("stage", "stage"), ("method", "method")):
        if f in changed and key in d["skipped"]:
            d["skipped"].remove(key)
    return bool(changed)


def _next(d: dict[str, Any]) -> str:
    have = {"crop": d["crop"], "area": d["areaM2"], "soil": d["soilType"], "stage": d["growthStage"], "method": d["method"]}
    for f in ORDER:
        if have[f] is None and f not in d["skipped"]:
            return "area_pending" if f == "area" and d.get("areaInput") and d["areaInput"].get("unit") is None else f
    return "confirm"


def _summary(d: dict[str, Any], lang: str) -> str:
    rest = ""
    if d["soilType"]:
        rest += ", " + SOIL_NAME[lang][d["soilType"]]
    if d["growthStage"]:
        rest += ", " + STAGE_NAME[lang][d["growthStage"]]
    if d["method"]:
        rest += ", " + METHOD_NAME[lang][d["method"]]
    return _t("summary", lang, crop=_crop_label(d["crop"] or "", lang), area=_label_area(d["areaInput"], lang), rest=rest)


def _out(d: dict[str, Any], lang: str, intent: str, changed: list[str], warnings: list[str], catalogue: list[dict[str, Any]],
         existing: list[str], ack: str | None, asking: str | None, asked_before: str | None = None) -> dict[str, Any]:
    nxt = asking if asking in ("confirm", "change") and intent in ("confirm", "deny") else _next(d)
    if intent in ("cancel",):
        nxt = None
    if ack is None:
        if warnings:
            ack = " ".join(warnings)
        elif intent == "unclear":
            ack = _t("sorry", lang)
        elif changed and nxt != "area_pending":
            bits = []
            if d["crop"] and "crop" in changed:
                bits.append(_crop_label(d["crop"], lang))
            if "area" in changed:
                bits.append(_label_area(d["areaInput"], lang))
            for key, field, table in (("soil", "soilType", SOIL_NAME), ("stage", "growthStage", STAGE_NAME)):
                if key in changed and d[field]:
                    bits.append(table[lang][d[field]])
            if "method" in changed and d["method"]:
                bits.append(METHOD_NAME[lang][d["method"]])
            ack = _t("got", lang, x=", ".join(b for b in bits if b)) if bits else ""
        else:
            ack = ""
    question = ""
    if intent == "confirm" or (warnings and nxt == "area"):
        pass  # confirmed, or the warning above already asks for the size
    elif nxt == "area_pending":
        v = d["areaInput"]["value"]
        question = _t("area_unit", lang, v=int(v) if float(v).is_integer() else v)
    elif nxt == "confirm":
        question = _summary(d, lang) + " " + _t("confirm", lang)
    elif nxt in Q:
        question = _t(nxt, lang)
    assumed = [f for f, key in (("soilType", "soil"), ("growthStage", "stage"), ("method", "method")) if not d[f]
               and (key in d["skipped"] or nxt == "confirm")]
    ready = d["crop"] is not None and d["areaM2"] is not None
    payload = zone_payload(d, catalogue, existing) if ready else None
    return {"language": lang, "intent": intent, "draft": d, "changed": changed, "warnings": warnings,
            "asking": nxt if nxt != "area_pending" else "area", "ack": ack, "question": question,
            "speech": " ".join(x for x in (ack, question) if x), "ready": ready and nxt == "confirm" or intent == "confirm" and ready,
            "assumed": assumed, "zone": payload, "summary": _summary(d, lang) if ready else ""}

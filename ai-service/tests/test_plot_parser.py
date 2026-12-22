from __future__ import annotations

import pytest

from app.plots.parser import ACRE_M2, parse

CAT = [{"name": n, "maxRootDepthM": r} for n, r in (("Tomato", 1.0), ("Onion", 0.4), ("Sugarcane", 1.2), ("Wheat", 1.2), ("Cotton", 1.5))]


def talk(lang, *turns, existing=()):
    d = asking = None
    r = {}
    for t in turns:
        r = parse(t, lang, d, asking, CAT, list(existing))
        d, asking = r["draft"], r["asking"]
    return r


@pytest.mark.parametrize("lang,text,crop,acres", [
    ("hi", "मेरे पास टमाटर का 21 एकड़ है", "Tomato", 21),
    ("en", "mere paas tamatar ka 21 acre hai", "Tomato", 21),
    ("mr", "माझ्याकडे साडे तीन एकर कांदा आहे", "Onion", 3.5),
    ("hi", "डेढ़ एकड़ गेहूं", "Wheat", 1.5),
    ("en", "sugarcane twenty one acres", "Sugarcane", 21),
    ("mr", "तीस गुंठे ऊस", "Sugarcane", 30 / 40),
    ("en", "I have 2 acre 10 guntha of cotton", "Cotton", 2.25),
    ("hi", "ढाई एकड़ प्याज", "Onion", 2.5),
])
def test_one_sentence_fills_crop_and_area(lang, text, crop, acres):
    r = talk(lang, text)
    assert r["draft"]["crop"] == crop
    assert r["draft"]["areaM2"] == pytest.approx(acres * ACRE_M2, rel=1e-3)
    assert r["asking"] == "soil"  # it asks the next thing, not the same thing again


def test_hectare_and_square_metres():
    assert talk("en", "tomato 2 hectares")["draft"]["areaM2"] == 20000
    assert talk("en", "onion 500 square metres")["draft"]["areaM2"] == 500


def test_bare_number_then_unit():
    r = talk("hi", "गेहूं", "पाँच")
    assert r["asking"] == "area" and "5" in r["question"]
    r = talk("hi", "गेहूं", "पाँच", "एकड़")
    assert r["draft"]["areaM2"] == pytest.approx(5 * ACRE_M2, rel=1e-3)


def test_bigha_is_not_guessed():
    r = talk("hi", "डेढ़ बीघा गन्ना")
    assert r["draft"]["areaM2"] is None and r["draft"]["crop"] == "Sugarcane" and r["asking"] == "area"


def test_full_conversation_in_hindi_creates_payload():
    r = talk("hi", "टमाटर 3 एकड़", "काली मिट्टी", "फूल आ रहे हैं", "ड्रिप", existing=["Tomato plot"])
    assert r["asking"] == "confirm"
    z = parse("हाँ", "hi", r["draft"], "confirm", CAT, ["Tomato plot"])
    assert z["intent"] == "confirm" and z["ready"]
    assert z["zone"] == {"name": "Tomato plot 2", "areaM2": pytest.approx(3 * ACRE_M2, abs=0.01), "crop": "Tomato", "soilType": "CLAY",
                         "growthStage": "MID_SEASON", "rootDepthM": 1.0, "irrigationEfficiency": 0.9}


def test_dont_know_uses_defaults_and_says_so():
    r = talk("en", "onion 1 acre", "I don't know", "skip", "don't know")
    assert r["asking"] == "confirm"
    assert set(r["assumed"]) == {"soilType", "growthStage", "method"}
    assert r["zone"]["soilType"] == "LOAM" and r["zone"]["growthStage"] == "DEVELOPMENT" and r["zone"]["irrigationEfficiency"] == 0.8


def test_correction_at_confirm_step():
    r = talk("en", "tomato 3 acres", "skip", "skip", "skip")
    r = parse("change area to 5 hectares", "en", r["draft"], "confirm", CAT, [])
    assert r["draft"]["areaM2"] == 50000 and r["asking"] == "confirm"


def test_no_then_what_to_change():
    r = talk("en", "tomato 3 acres", "skip", "skip", "skip")
    r = parse("no", "en", r["draft"], "confirm", CAT, [])
    assert r["intent"] == "deny" and r["asking"] == "change"


def test_absurd_size_is_rejected():
    r = talk("en", "tomato 90000 hectares")
    assert r["draft"]["areaM2"] is None and r["warnings"]


def test_crop_missing_from_catalogue_is_said():
    r = talk("en", "grapes 2 acre")
    assert r["draft"]["crop"] is None and "Grapes" in " ".join(r["warnings"])


def test_cancel_and_restart():
    assert talk("en", "tomato 3 acres", "cancel")["intent"] == "cancel"
    assert talk("en", "tomato 3 acres", "start over")["draft"]["crop"] is None


def test_red_onion_is_not_red_soil():
    r = talk("en", "red onion 2 acres")
    assert r["draft"]["crop"] == "Onion" and r["draft"]["soilType"] is None


async def test_parse_endpoint(client):
    r = await client.post("/v1/plots/parse", json={"text": "टमाटर का 21 एकड़", "language": "hi"})
    assert r.status_code == 200 and r.json()["draft"]["crop"] == "Tomato" and r.json()["asking"] == "soil"

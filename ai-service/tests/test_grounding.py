from __future__ import annotations

import pytest

from app.agent import grounding, guards

PLAN = {"zones": [{"name": "Cane plot A", "runtimeMinutes": 267, "requiredWaterM3": 53.3,
                   "plannedStart": "2026-12-17T22:00:00+05:30", "usableWaterPct": 79}]}
STATUS = {"state": "RUNNING", "deliveredVolumeL": 21400, "targetVolumeL": 53300}
RAIN = {"facts": {"forecastRainMm": 6, "rainProbabilityPct": 40}}
WHATIF = {"budgetPercent": 50, "unmetM3": 33.3, "zones": [{"allocatedM3": 40.0}, {"allocatedM3": 20.0}]}

OK = [
    ("Water at 10 pm for 4 hours 27 minutes.", [PLAN]),
    ("Start at 22:00.", [PLAN]),
    ("The run is 267 minutes, 4 hours 27 minutes.", [PLAN]),
    ("It needs 53.3 cubic metres.", [PLAN]),
    ("It needs about 53 cubic metres.", [PLAN]),
    ("That is 53300 litres.", [PLAN]),
    ("Pump for 267 minutes.", [PLAN]),
    ("Pump for about 4.5 hours.", [PLAN]),
    ("Usable water left is 79%.", [PLAN]),
    ("21400 litres measured so far.", [STATUS]),
    ("21,400 litres measured so far.", [STATUS]),
    ("21.4 cubic metres so far.", [STATUS]),
    ("Rain 6 mm, 40% chance.", [RAIN]),
    ("With 50% water, 33.3 cubic metres stays unmet.", [WHATIF]),
    ("Onion gets 40 and cane gets 20 cubic metres.", [WHATIF]),
    ("The soil still has enough water.", []),
    ("Hello, how can I help?", []),
    ("आज रात्री 10 वाजता 4 तास 27 मिनिटे पाणी द्या.", [PLAN]),
    ("आज रात्री १० वाजता पाणी द्या.", [PLAN]),
    ("पंप २६७ मिनिटे चालेल.", [PLAN]),
    ("आतापर्यंत 21400 लिटर पाणी मोजले.", [STATUS]),
    ("बारिश 6 मिमी, 40% संभावना है।", [RAIN]),
    ("रात 10 बजे 4 घंटे 27 मिनट पानी दें।", [PLAN]),
    ("एक सेन्सरवर शंका आहे.", []),
    ("एक सेंसर पर शक है।", []),
    ("दहा वाजता पाणी द्या.", [PLAN]),
    ("रात दस बजे पानी दें।", [PLAN]),
    ("It will take about four hours.", [PLAN]),
    ("आधे पानी में 33.3 घनमीटर कम पड़ेगा।", [WHATIF]),
    ("Water at 10:00 pm.", [PLAN]),
]

BAD = [
    ("Water for 5 hours.", [PLAN]),
    ("Water for 300 minutes.", [PLAN]),
    ("It needs 60 cubic metres.", [PLAN]),
    ("Start at 11 pm.", [PLAN]),
    ("Start at 23:00.", [PLAN]),
    ("Start at 22:30.", [PLAN]),
    ("Usable water left is 90%.", [PLAN]),
    ("30000 litres so far.", [STATUS]),
    ("Rain 20 mm expected.", [RAIN]),
    ("90% chance of rain.", [RAIN]),
    ("50 cubic metres unmet.", [WHATIF]),
    ("Water for 4 hours.", []),
    ("You will save 20 percent.", [PLAN]),
    ("Water for three hours.", [PLAN]),
    ("आज रात्री 11 वाजता पाणी द्या.", [PLAN]),
    ("पंप ५०० मिनिटे चालेल.", [PLAN]),
    ("आतापर्यंत 99000 लिटर पाणी.", [STATUS]),
    ("बारिश 25 मिमी होगी।", [RAIN]),
    ("रात 11 बजे पानी दें।", [PLAN]),
    ("दोन तास पाणी द्या.", [PLAN]),
    ("पाच तास पानी दें।", [PLAN]),
    ("Water 7 litres.", []),
    ("Pump runs 12 minutes.", [PLAN]),
    ("तीन घंटे चलेगा।", [PLAN]),
]


@pytest.mark.parametrize("reply,results", OK)
def test_grounded_replies_pass(reply, results):
    out = grounding.check(reply, results)
    assert out["ok"], out


@pytest.mark.parametrize("reply,results", BAD)
def test_ungrounded_replies_fail(reply, results):
    out = grounding.check(reply, results)
    assert not out["ok"] and out["violations"]


def test_at_least_forty_cases():
    assert len(OK) + len(BAD) >= 40 and len(OK) >= 20 and len(BAD) >= 20


def test_ids_and_versions_do_not_whitelist_numbers():
    results = [{"modelVersion": "unversioned-9a8b7c", "actionId": "ab123456"}]
    assert not grounding.check("Water for 9 hours.", results)["ok"]


def test_result_structure():
    assert set(grounding.check("hi", [])) == {"ok", "violations"}


@pytest.mark.parametrize("text", [
    "Water has been delivered to the cane plot.",
    "Done, the water is delivered. Do not worry.",
    "पाणी दिले गेले आहे.",
    "सिंचाई पूरी हो गई।",
])
def test_delivery_claim_blocked_unless_measured(text):
    assert guards.check_claims(text, [("get_zone_status", STATUS)])
    done = {"state": "COMPLETED", "deliveredVolumeL": 100}
    assert not guards.check_claims(text, [("get_zone_status", done)])


def test_negated_delivery_is_fine_and_action_claims_blocked():
    assert not guards.check_claims("Water is not delivered yet.", [])
    assert guards.check_claims("I have started the pump.", [])
    assert guards.check_claims("चालू केले आहे.", [])

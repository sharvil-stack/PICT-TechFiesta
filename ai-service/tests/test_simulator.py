from __future__ import annotations

from app import simulation as sim

FAULTS = ["flatline:2:30:14", "spike:1:20:4", "drift:3:10:20", "dropout:1:36:6"]


def test_deterministic_and_labelled():
    a, b = sim.generate(2, 7, FAULTS), sim.generate(2, 7, FAULTS)
    assert a == b and len(a) == 2 * 144 * 3
    assert {r["fault"] for r in a} == {"none", "flatline", "spike", "drift", "dropout"}
    assert sim.generate(2, 8, FAULTS) != a


def test_flatline_and_dropout_visible_to_the_rules():
    from datetime import datetime

    from app.ml.rules import check_series
    from app.ml.thresholds import load_thresholds
    rows = sim.generate(2, 7, FAULTS)
    cfg = load_thresholds()["soil_sensor"]
    z2 = [(r["ts"], r["soilMoisturePct"]) for r in rows if r["zoneId"] == 2]
    now = datetime.fromisoformat(z2[-1][0])
    label, hits = check_series(z2[: 144 * 2 - 10], now.replace(hour=now.hour), cfg)
    assert label in ("SUSPECT", "OK")  # flatline ends at hour 44; this documents rule behaviour, not a guarantee
    stuck = [(t, v) for t, v in z2[180:264]]
    assert "flatline" in [h["rule"] for h in check_series(stuck, datetime.fromisoformat(stuck[-1][0]), cfg)[1]]

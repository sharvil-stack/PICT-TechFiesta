from __future__ import annotations

import json
import math
from datetime import datetime, timedelta

import joblib
import numpy as np
import pandas as pd
import pytest
import yaml
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import make_pipeline

from app.ml import rules
from app.ml.adapters import PumpAnomalyAdapter, SoilMoistureAdapter, WaterDemandAdapter
from app.ml.features import IST, FeatureError, build_features, check_features, litres_between
from app.ml.registry import Registry
from app.ml.thresholds import load_thresholds

NOW = datetime(2026, 12, 17, 16, 0, tzinfo=IST)
CFG = load_thresholds()["soil_sensor"]


def points(values, step_min=10, end=NOW):
    n = len(values)
    return [((end - timedelta(minutes=step_min * (n - 1 - i))).isoformat(), v) for i, v in enumerate(values)]


# ---- rules -------------------------------------------------------------------------------
def test_healthy_series_is_ok():
    label, hits = rules.check_series(points([50 + math.sin(i / 5) * 3 for i in range(150)]), NOW, CFG)
    assert label == "OK" and hits == []


def test_out_of_range_is_failed():
    label, hits = rules.check_series(points([50, 51, 140, 52]), NOW, CFG)
    assert label == "FAILED" and hits[0]["rule"] == "out_of_range"
    assert rules.check_series(points([50, -3]), NOW, CFG)[0] == "FAILED"


def test_stale_reading():
    label, hits = rules.check_series(points([50, 51, 52], end=NOW - timedelta(minutes=26)), NOW, CFG)
    assert label == "SUSPECT" and "stale" in [h["rule"] for h in hits]
    assert rules.check_series(points([50, 51, 52], end=NOW - timedelta(minutes=24)), NOW, CFG)[0] == "OK"


def test_flatline_needs_twelve_hours():
    label, hits = rules.check_series(points([61.0] * 90), NOW, CFG)  # 14.9 h flat
    assert label == "SUSPECT" and [h["rule"] for h in hits] == ["flatline"]
    assert rules.check_series(points([61.0] * 40), NOW, CFG)[0] == "OK"  # 6.5 h: too short to judge
    wiggle = [61.0 + (0.5 if i % 2 else 0) for i in range(90)]
    assert rules.check_series(points(wiggle), NOW, CFG)[0] == "OK"


def test_spike_and_normal_irrigation_ramp():
    label, hits = rules.check_series(points([50, 50, 95, 50]), NOW, CFG)
    assert label == "SUSPECT" and "spike" in [h["rule"] for h in hits]
    assert rules.check_series(points([40, 48, 56, 64, 70]), NOW, CFG)[0] == "OK"  # gradual wetting


def test_dropout_gap_and_empty_values():
    gap = [((NOW - timedelta(minutes=m)).isoformat(), 50.0) for m in (200, 190, 100, 90, 10, 0)]
    assert "dropout" in [h["rule"] for h in rules.check_series(gap, NOW, CFG)[1]]
    nulls = points([50, None, 51, None])
    assert "dropout" in [h["rule"] for h in rules.check_series(nulls, NOW, CFG)[1]]
    label, hits = rules.check_series(points([None, None]), NOW, CFG)
    assert label == "SUSPECT" and hits[0]["rule"] == "dropout"


def test_label_merge_takes_the_more_severe():
    assert rules.worst("OK", "SUSPECT") == "SUSPECT" and rules.worst("SUSPECT", "FAILED", "OK") == "FAILED"
    assert rules.worst() == "OK"


def test_reasons_name_the_rule():
    _, hits = rules.check_series(points([50, 150]), NOW, CFG)
    assert hits[0]["rule"] == "out_of_range" and "outside" in hits[0]["detail"]


# ---- dummy-model adapters (built inside the test) ----------------------------------------------
def make_dir(tmp_path, adapter, model, cols, extra=None):
    d = tmp_path / adapter
    d.mkdir()
    joblib.dump((model, cols), d / "model.joblib")
    meta = {"name": adapter, "version": "t1", "adapter": adapter, "artifact": "model.joblib",
            "feature_names": cols, "trained_on": "dummy", "disclaimer": "dummy", "ranges": {"a": [0, 10]},
            "training_months": [2, 3]}
    (d / "metadata.json").write_text(json.dumps(meta))
    (d / "feature_map.yaml").write_text(yaml.safe_dump({"optional": ["b"]}))
    return d


def fitted(cols, y):
    x = pd.DataFrame(np.random.default_rng(0).normal(size=(30, len(cols))), columns=cols)
    return make_pipeline(SimpleImputer(), LinearRegression()).fit(x, np.full(30, y))


def test_soil_adapter_adds_delta_and_clips(tmp_path):
    a = SoilMoistureAdapter(make_dir(tmp_path, "soil_moisture", fitted(["soil_moisture", "b"], 5.0),
                                     ["soil_moisture", "b"]))
    a.load()
    out = a.predict([{"soil_moisture": 60.0, "b": 1.0}, {"soil_moisture": 98.0, "b": 1.0}])
    assert out[0]["predictedSoilMoisturePct"] == 65.0 and out[1]["predictedSoilMoisturePct"] == 100.0


def test_water_adapter_never_negative(tmp_path):
    cols = ["water_vol_past_24h", "b"]
    a = WaterDemandAdapter(make_dir(tmp_path, "water_demand", fitted(cols, -500.0), cols))
    a.load()
    assert a.predict([{"water_vol_past_24h": 100.0, "b": 1.0}])[0]["predictedNext24hL"] == 0.0


def test_adapter_validates_missing_required_and_reports_imputed(tmp_path):
    a = SoilMoistureAdapter(make_dir(tmp_path, "soil_moisture", fitted(["soil_moisture", "b"], 1.0),
                                     ["soil_moisture", "b"]))
    a.load()
    assert a.validate_input({"soil_moisture": 1, "b": None})[1] == ["b"]
    with pytest.raises(FeatureError) as e:
        a.validate_input({"b": 1})
    assert e.value.missing == ["soil_moisture"]
    with pytest.raises(FeatureError):
        a.validate_input({"soil_moisture": "abc", "b": 1})
    with pytest.raises(FeatureError):
        a.validate_input({"soil_moisture": math.inf, "b": 1})


def test_adapter_warnings_for_season_and_range(tmp_path):
    a = SoilMoistureAdapter(make_dir(tmp_path, "soil_moisture", fitted(["a", "b"], 1.0), ["a", "b"]))
    a.load()
    w = a.warnings({"a": 99.0, "b": 1.0}, month=12)
    assert any("training season" in x for x in w) and any("Outside the training range: a" in x for x in w)
    assert a.warnings({"a": 5.0, "b": 1.0}, month=2) == []


def test_metadata_mismatch_blocks_load(tmp_path):
    d = make_dir(tmp_path, "soil_moisture", fitted(["a", "b"], 1.0), ["a", "b"])
    meta = json.loads((d / "metadata.json").read_text())
    meta["feature_names"] = ["a", "x"]
    (d / "metadata.json").write_text(json.dumps(meta))
    with pytest.raises(ValueError):
        SoilMoistureAdapter(d).load()


def test_pump_adapter_from_telemetry(tmp_path):
    channels = ["c1", "c2"]
    cols = channels + [f"{c}_std" for c in channels]
    rng = np.random.default_rng(1)
    x = pd.DataFrame(rng.normal(size=(60, 4)), columns=cols)
    y = np.arange(60) % 2
    d = tmp_path / "pump_anomaly"
    d.mkdir()
    joblib.dump((RandomForestClassifier(n_estimators=5, random_state=0).fit(x, y), cols), d / "model.joblib")
    (d / "metadata.json").write_text(json.dumps({"name": "sensor_anomaly", "version": "t", "adapter": "pump_anomaly",
                                                 "artifact": "model.joblib", "feature_names": cols,
                                                 "trained_on": "d", "disclaimer": "d"}))
    a = PumpAnomalyAdapter(d)
    a.load()
    healthy = [{"c1": float(v), "c2": float(w)} for v, w in rng.normal(size=(400, 2))]
    row = a.from_telemetry(healthy, healthy[:60])
    assert list(row) == cols and 0 <= a.predict([row])[0]["score"] <= 1
    with pytest.raises(FeatureError):
        a.from_telemetry(healthy[:100], healthy[:60])
    with pytest.raises(FeatureError) as e:
        a.from_telemetry(healthy, [{"c1": 1.0}] * 60)
    assert e.value.missing == ["c2"]


def test_registry_survives_one_broken_model(tmp_path):
    good = make_dir(tmp_path, "soil_moisture", fitted(["a", "b"], 1.0), ["a", "b"])
    (tmp_path / "water_demand").mkdir()
    reg = Registry(tmp_path)
    assert "soil_moisture" in reg.models and "water_demand" in reg.errors and "sensor_anomaly" in reg.errors
    assert good.exists()


# ---- feature builder ---------------------------------------------------------------------------
def readings(hours=26, step=10, end=NOW, base=60.0):
    out, n = [], int(hours * 60 / step)
    for i in range(n, -1, -1):
        t = end - timedelta(minutes=step * i)
        out.append({"ts": t.isoformat(), "soilMoisturePct": base + 0.01 * (n - i), "ecUsCm": 150.0, "ph": None,
                    "airTempC": 20.0, "humidityPct": 50.0, "rainMm": 0.0, "pressureHpa": 1010.0, "windKmh": 5.0,
                    "radiationWm2": 100.0, "soilTemp0to7C": 20.0, "soilTemp7to18C": 19.0})
    return out


FMAP = yaml.safe_load(open("models/soil_moisture/feature_map.yaml"))
NAMES = json.load(open("models/soil_moisture/metadata.json"))["feature_names"]


def test_litres_between_prorates_overlap():
    ev = [{"start": (NOW - timedelta(hours=2)).isoformat(), "end": NOW.isoformat(), "deliveredVolumeL": 1000}]
    assert litres_between(ev, NOW - timedelta(hours=1), NOW) == pytest.approx(500)
    assert litres_between(ev, NOW - timedelta(hours=5), NOW - timedelta(hours=3)) == 0


def test_build_features_definitions():
    ev = [{"start": (NOW - timedelta(hours=3)).isoformat(), "end": (NOW - timedelta(hours=2)).isoformat(),
           "deliveredVolumeL": 600}]
    f, imputed = build_features(readings(), ev, 4, FMAP, NAMES)
    assert list(f) == NAMES and f["sector"] == 4 and f["quarter"] == 4 and f["day_period"] == 1
    assert f["current_class"] == 1  # 60.x in sector 4 is in the 50-80 band, as in the training data
    assert f["water_vol_past_4h"] == pytest.approx(600) and f["hours_since_irrigation"] == pytest.approx(2)
    assert f["sm_diff_1h"] == pytest.approx(0.06, abs=1e-6) and f["sm_trend_6h"] == pytest.approx(0.06, abs=1e-6)
    assert math.isnan(f["ph"]) and "ph" in imputed and "ec" not in imputed
    assert f["sm_min_24h"] <= f["sm_mean_24h"] <= f["sm_max_24h"]


def test_build_features_errors():
    with pytest.raises(FeatureError, match="at least 20"):
        build_features(readings(hours=5), [], 4, FMAP, NAMES)
    with pytest.raises(FeatureError, match="No soil-moisture"):
        build_features([{"ts": NOW.isoformat()}], [], 4, FMAP, NAMES)
    with pytest.raises(FeatureError, match="history"):
        build_features(readings(), None, 4, FMAP, NAMES)
    with pytest.raises(FeatureError, match="analog_sector"):
        build_features(readings(), [], 9, FMAP, NAMES)
    broken = [{k: v for k, v in r.items() if k != "airTempC"} for r in readings()]
    with pytest.raises(FeatureError) as e:
        build_features(broken, [], 4, FMAP, NAMES)
    assert "weather_temp" in e.value.missing  # named precisely, never defaulted


def test_check_features_orders_and_flags():
    ordered, imputed = check_features({"b": 2, "a": 1}, {"optional": ["b"]}, ["a", "b"])
    assert list(ordered) == ["a", "b"] and imputed == []


# ---- real models and endpoints -------------------------------------------------------------------
def test_real_models_load_and_have_honest_metadata():
    reg = Registry(__import__("app.config", fromlist=["ROOT"]).ROOT / "models")
    assert reg.errors == {} and set(reg.models) == {"soil_moisture", "water_demand", "sensor_anomaly"}
    for a in reg.models.values():
        assert a.metadata["disclaimer"] and a.metadata["version"] and "public" in a.metadata["trained_on"]
    assert "PUMP" in reg.models["sensor_anomaly"].metadata["task"]


async def test_soil_endpoint_from_core(client):
    r = await client.post("/v1/ml/soil-moisture/predict", json={"zoneId": 1})
    body = r.json()
    assert r.status_code == 200 and 0 <= body["predictedSoilMoisturePct"] <= 100
    assert body["modelVersion"] and body["trainedOn"] and body["disclaimer"] and body["latencyMs"] >= 0
    assert body["inputsUsed"]["source"] == "core" and "ph" in body["inputsUsed"]["imputed"]
    assert any("outside the training season" in w for w in body["warnings"])  # December


async def test_water_endpoint_and_batch(client):
    r = await client.post("/v1/ml/water-demand/predict", json={"zoneId": 2})
    assert r.status_code == 200 and r.json()["predictedNext24hL"] >= 0
    b = (await client.post("/v1/ml/water-demand/predict/batch",
                           json={"items": [{"zoneId": 2}, {"zoneId": 99}, {"readings": [{"ts": "x"}]}]})).json()
    assert "predictedNext24hL" in b["results"][0] and "error" in b["results"][1] and "error" in b["results"][2]


async def test_unknown_zone_has_no_analog_sector_so_model_not_ready(client):
    r = await client.post("/v1/ml/soil-moisture/predict", json={"zoneId": 7})
    assert r.status_code in (404, 422)
    r = await client.post("/v1/ml/soil-moisture/predict", json={"readings": readings(), "irrigationEvents": []})
    assert r.status_code == 422 and r.json()["code"] == "MODEL_NOT_READY" and "analog_sector" in r.json()["message"]


async def test_model_not_ready_names_missing_feature(client):
    broken = [{k: v for k, v in x.items() if k != "soilTemp0to7C"} for x in readings()]
    r = await client.post("/v1/ml/soil-moisture/predict", json={"readings": broken, "irrigationEvents": [],
                                                                "analogSector": 4})
    assert r.status_code == 422 and r.json()["code"] == "MODEL_NOT_READY"
    assert r.json()["details"]["missing"] == ["soil_temperature_0-7cm"]


async def test_direct_features_and_extra_fields_rejected(client):
    meta = json.load(open("models/soil_moisture/metadata.json"))
    feats = {k: 1.0 for k in meta["feature_names"]}
    ok = await client.post("/v1/ml/soil-moisture/predict", json={"features": feats})
    assert ok.status_code == 200 and ok.json()["inputsUsed"]["source"] == "request.features"
    assert (await client.post("/v1/ml/soil-moisture/predict", json={"zoneId": 1, "typo": 1})).status_code == 422


async def test_anomaly_rules_on_soil_readings(client):
    body = (await client.post("/v1/ml/sensor-anomaly/score", json={"zoneId": 1})).json()
    assert body["label"] == "OK" and body["mlApplied"] is False and body["rulesApplied"] and body["score"] is None
    bad = (await client.post("/v1/ml/sensor-anomaly/score", json={"readings": [
        {"ts": (NOW + timedelta(minutes=5) - timedelta(minutes=m)).isoformat(), "soilMoisturePct": v}
        for m, v in ((20, 50), (10, 140), (0, 51))]})).json()
    assert bad["label"] == "FAILED" and bad["reasons"][0].startswith("rule:out_of_range")
    assert "disclaimer" in bad and "rules only" in bad["note"]


async def test_suspect_is_never_described_as_failed(client, farm):
    farm.suspect.add(1)
    body = (await client.post("/v1/ml/sensor-anomaly/score", json={"zoneId": 1})).json()
    assert body["label"] == "SUSPECT" and any("flatline" in r for r in body["reasons"])


async def test_pump_model_scores_telemetry(client):
    meta = json.load(open("models/sensor_anomaly/metadata.json"))
    channels = [c for c in meta["feature_names"] if not c.endswith("_std")]
    rng = np.random.default_rng(3)
    base = [{c: float(v) for c, v in zip(channels, row, strict=True)} for row in rng.normal(size=(400, len(channels)))]
    shifted = [{c: v + 6 for c, v in r.items()} for r in base[:60]]
    body = (await client.post("/v1/ml/sensor-anomaly/score", json={"pumpTelemetry": {"baseline": base, "window": shifted}})).json()
    assert body["mlApplied"] and body["score"] is not None and 0 <= body["score"] <= 1
    assert "pump" in body["note"] and body["label"] in ("OK", "SUSPECT", "FAILED")
    short = await client.post("/v1/ml/sensor-anomaly/score", json={"pumpTelemetry": {"baseline": base[:10], "window": base[:10]}})
    assert short.status_code == 422 and short.json()["code"] == "MODEL_NOT_READY"
    assert (await client.post("/v1/ml/sensor-anomaly/score", json={})).status_code == 422


async def test_models_endpoint_lists_metadata_and_disclaimers(client):
    body = (await client.get("/v1/ml/models")).json()
    assert {m["name"] for m in body["models"]} == {"soil_moisture", "water_demand", "sensor_anomaly"}
    assert all(m["disclaimer"] and m["metrics"] for m in body["models"]) and body["errors"] == {}


async def test_anomaly_batch(client):
    r = (await client.post("/v1/ml/sensor-anomaly/batch", json={"items": [{"zoneId": 1}, {}]})).json()
    assert r["results"][0]["label"] == "OK" and "error" in r["results"][1]

"""One adapter per model type, chosen by metadata['adapter']."""
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import yaml

from app.ml.features import FeatureError, check_features


class ModelAdapter:
    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.metadata: dict[str, Any] = json.loads((directory / "metadata.json").read_text("utf-8"))
        fmap = directory / "feature_map.yaml"
        self.feature_map: dict[str, Any] = yaml.safe_load(fmap.read_text("utf-8")) if fmap.exists() else {}
        self.model: Any = None
        self.features: list[str] = []
        self._lock = threading.Lock()

    def load(self) -> None:
        # Unpickling runs code: only ever load model files you trained or trust.
        self.model, self.features = joblib.load(self.directory / self.metadata["artifact"])
        if list(self.features) != self.metadata["feature_names"]:
            raise ValueError("feature_names in metadata.json do not match the model file")

    def validate_input(self, values: dict[str, Any]) -> tuple[dict[str, float], list[str]]:
        return check_features(values, self.feature_map, self.features)

    def warnings(self, values: dict[str, float], month: int | None) -> list[str]:
        out = []
        seasons = self.metadata.get("training_months")
        if month and seasons and month not in seasons:
            out.append("Date is outside the training season (Feb-Sep); the estimate is less reliable.")
        outside = [k for k, (lo, hi) in self.metadata.get("ranges", {}).items()
                   if k in values and not np.isnan(values[k]) and not lo <= values[k] <= hi
                   and k not in ("doy_sin", "doy_cos", "quarter")]
        if outside:
            out.append(f"Outside the training range: {', '.join(outside)}.")
        return out

    def _frame(self, rows: list[dict[str, float]]) -> pd.DataFrame:
        return pd.DataFrame(rows, columns=self.features)

    def predict(self, rows: list[dict[str, float]]) -> list[dict[str, Any]]:
        raise NotImplementedError


class SoilMoistureAdapter(ModelAdapter):
    def predict(self, rows: list[dict[str, float]]) -> list[dict[str, Any]]:
        with self._lock:
            delta = self.model.predict(self._frame(rows))
        return [{"currentSoilMoisturePct": round(r["soil_moisture"], 2),
                 "predictedChange": round(float(d), 2),
                 "predictedSoilMoisturePct": round(float(np.clip(r["soil_moisture"] + d, 0, 100)), 2),
                 "horizonHours": 24} for r, d in zip(rows, delta, strict=False)]


class WaterDemandAdapter(ModelAdapter):
    def predict(self, rows: list[dict[str, float]]) -> list[dict[str, Any]]:
        with self._lock:
            delta = self.model.predict(self._frame(rows))
        return [{"past24hL": round(r["water_vol_past_24h"], 1),
                 "predictedNext24hL": round(float(max(0.0, r["water_vol_past_24h"] + d)), 1),
                 "horizonHours": 24} for r, d in zip(rows, delta, strict=False)]


class PumpAnomalyAdapter(ModelAdapter):
    @property
    def channels(self) -> list[str]:
        return [f for f in self.features if not f.endswith("_std")]

    def from_telemetry(self, baseline: list[dict[str, float]],
                       window: list[dict[str, float]]) -> dict[str, float]:
        """Same preprocessing as training: z-score on healthy rows, then 60-row mean and std."""
        missing = sorted({c for c in self.channels for r in baseline + window if r.get(c) is None})
        if missing:
            raise FeatureError(f"Missing pump channel(s): {', '.join(missing)}", missing)
        if len(baseline) < 400 or len(window) < 60:
            raise FeatureError("Need at least 400 healthy baseline rows and 60 recent rows.",
                               ["pumpTelemetry"])
        base = pd.DataFrame(baseline)[self.channels].astype(float)
        recent = pd.DataFrame(window)[self.channels].astype(float).tail(60)
        z = (recent - base.mean()) / (base.std() + 1e-9)
        row = z.mean().to_dict()
        row.update(z.std().add_suffix("_std").to_dict())
        return self.validate_input(row)[0]

    def validate_input(self, values: dict[str, Any]) -> tuple[dict[str, float], list[str]]:
        return check_features(values, {"optional": []}, self.features)

    def predict(self, rows: list[dict[str, float]]) -> list[dict[str, Any]]:
        with self._lock:
            probability = self.model.predict_proba(self._frame(rows))[:, 1]
        return [{"score": round(float(p), 3)} for p in probability]


ADAPTERS: dict[str, type[ModelAdapter]] = {
    "soil_moisture": SoilMoistureAdapter, "water_demand": WaterDemandAdapter,
    "pump_anomaly": PumpAnomalyAdapter,
}

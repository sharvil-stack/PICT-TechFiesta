"""Prediction use-cases shared by the REST endpoints and the chat tool."""
from __future__ import annotations

import time
from collections.abc import Callable
from datetime import datetime
from typing import Any

from app.api.errors import ServiceError
from app.core.client import CoreClient
from app.ml.adapters import ModelAdapter, PumpAnomalyAdapter
from app.ml.features import IST, FeatureError, build_features, parse_ts
from app.ml.registry import Registry
from app.ml.rules import check_series, worst
from app.ml.schemas import AnomalyRequest, PredictRequest
from app.ml.thresholds import load_thresholds


class MLService:
    def __init__(self, registry: Registry, core: CoreClient) -> None:
        self.registry, self.core = registry, core
        self.thresholds = load_thresholds()
        self.now: Callable[[], datetime] = lambda: datetime.now(IST)  # tests replace this

    @staticmethod
    def _envelope(adapter: ModelAdapter, started: float) -> dict[str, Any]:
        m = adapter.metadata
        return {"model": m["name"], "modelVersion": m["version"], "trainedOn": m["trained_on"],
                "disclaimer": m["disclaimer"], "latencyMs": round((time.perf_counter() - started) * 1000, 1)}

    async def predict(self, name: str, req: PredictRequest) -> dict[str, Any]:
        started = time.perf_counter()
        adapter = self.registry.get(name)
        month = None
        try:
            if req.features is not None:
                row, imputed = adapter.validate_input(req.features)
                source = "request.features"
            else:
                readings, events, source = req.readings, req.irrigationEvents, "request.readings"
                sector = req.analogSector
                if req.zoneId is not None:
                    sector = sector or adapter.feature_map["analog_sector"].get(str(req.zoneId))
                    if sector is None and "analog_sector_by_crop" in adapter.feature_map:
                        by_crop = adapter.feature_map["analog_sector_by_crop"]
                        crop = (await self.core.zone_crop(req.zoneId) or "").lower()
                        sector = by_crop.get(crop, by_crop.get("default")) if crop else None
                    if readings is None:
                        readings = (await self.core.readings(req.zoneId, 26))["readings"]
                        events = (await self.core.history(req.zoneId, 11))["events"]
                        source = "core"
                if sector is None:
                    raise FeatureError("No analog_sector configured for this zone "
                                       "(feature_map.yaml) or given in the request.", ["analog_sector"])
                if not readings:
                    raise FeatureError("No readings supplied.", ["readings"])
                row, imputed = build_features(readings, events, int(sector), adapter.feature_map,
                                              adapter.features)
                month = max(parse_ts(r["ts"]) for r in readings).month
        except FeatureError as e:
            raise ServiceError("MODEL_NOT_READY", str(e), 422, {"missing": e.missing}) from e
        except (KeyError, ValueError, TypeError) as e:
            raise ServiceError("VALIDATION_ERROR", f"Bad reading or event: {e}", 422) from e
        result = adapter.predict([row])[0]
        return {**result, **self._envelope(adapter, started), "warnings": adapter.warnings(row, month),
                "inputsUsed": {"source": source, "imputed": imputed,
                               "features": {k: (None if v != v else round(v, 4)) for k, v in row.items()}}}

    async def anomaly(self, req: AnomalyRequest) -> dict[str, Any]:
        started = time.perf_counter()
        adapter = self.registry.get("sensor_anomaly")
        assert isinstance(adapter, PumpAnomalyAdapter)
        score, labels, reasons, inputs = None, ["OK"], [], []
        rules_applied = False
        rule_hits: list[dict[str, str]] = []
        readings = req.readings
        if readings is None and req.zoneId is not None:
            readings = (await self.core.readings(req.zoneId, 24))["readings"]
        try:
            if readings is not None:
                if req.sensorId:
                    readings = [r for r in readings if r.get("sensorId", req.sensorId) == req.sensorId]
                cfg = self.thresholds["soil_sensor"]
                points = [(r["ts"], r.get("soilMoisturePct", r.get("value"))) for r in readings]
                label, hits = check_series(points, self.now(), cfg)
                labels.append(label)
                reasons += [f"rule:{h['rule']}: {h['detail']}" for h in hits]
                rule_hits = hits
                rules_applied = True
                inputs.append(f"{len(points)} soil readings")
            row = None
            if req.pumpTelemetry:
                row = adapter.from_telemetry(req.pumpTelemetry.baseline, req.pumpTelemetry.window)
                inputs.append("pump telemetry")
            elif req.features:
                row = adapter.validate_input(req.features)[0]
                inputs.append("pump features")
        except FeatureError as e:
            raise ServiceError("MODEL_NOT_READY", str(e), 422, {"missing": e.missing}) from e
        except (KeyError, ValueError, TypeError) as e:
            raise ServiceError("VALIDATION_ERROR", f"Bad reading: {e}", 422) from e
        if row is not None:
            score = adapter.predict([row])[0]["score"]
            cut = self.thresholds["pump_anomaly"]
            if score >= cut["suspect_probability"]:
                label = "FAILED" if score >= cut["failed_probability"] else "SUSPECT"
                labels.append(label)
                reasons.append(f"ml:pump_anomaly_probability {score}")
        if not rules_applied and row is None:
            raise ServiceError("VALIDATION_ERROR", "Give zoneId, readings, pumpTelemetry or features.", 422)
        note = ("Soil sensors are checked by rules only; the ML model covers pumps, not soil sensors."
                if row is None else "The ML score describes the pump, not a soil sensor.")
        return {"score": score, "label": worst(*labels), "reasons": reasons, "rules": rule_hits,
                "mlApplied": row is not None,
                "rulesApplied": rules_applied, "note": note, "inputsUsed": inputs,
                **self._envelope(adapter, started)}

"""Loads every model at startup; one failure never blocks the others."""
from __future__ import annotations

import logging
from pathlib import Path

from app.api.errors import ServiceError
from app.ml.adapters import ADAPTERS, ModelAdapter

log = logging.getLogger(__name__)
NAMES = ("soil_moisture", "water_demand", "sensor_anomaly")


class Registry:
    def __init__(self, model_dir: Path) -> None:
        self.models: dict[str, ModelAdapter] = {}
        self.errors: dict[str, str] = {}
        for name in NAMES:
            try:
                directory = model_dir / name
                adapter = ModelAdapter(directory)
                adapter = ADAPTERS[adapter.metadata["adapter"]](directory)
                adapter.load()
                self.models[name] = adapter
            except Exception as e:  # any load problem is reported through /ready
                log.error("model %s failed to load: %s", name, e)
                self.errors[name] = f"{type(e).__name__}: {e}"

    def get(self, name: str) -> ModelAdapter:
        if name not in self.models:
            raise ServiceError("MODEL_NOT_READY", f"Model '{name}' is not loaded.", 503,
                               {"error": self.errors.get(name)})
        return self.models[name]

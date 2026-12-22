from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class PredictRequest(BaseModel):
    """Give a zoneId (data is read from the core), or readings, or a ready feature dict."""
    model_config = ConfigDict(extra="forbid")
    zoneId: int | None = None
    analogSector: int | None = Field(None, ge=1, le=5)
    readings: list[dict[str, Any]] | None = Field(None, max_length=5000)
    irrigationEvents: list[dict[str, Any]] | None = Field(None, max_length=1000)
    features: dict[str, float | None] | None = None


class BatchPredictRequest(BaseModel):
    items: list[PredictRequest] = Field(min_length=1, max_length=50)


class PumpTelemetry(BaseModel):
    baseline: list[dict[str, float]] = Field(max_length=5000)
    window: list[dict[str, float]] = Field(max_length=5000)


class AnomalyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    zoneId: int | None = None
    sensorId: str | None = None
    readings: list[dict[str, Any]] | None = Field(None, max_length=5000)
    pumpTelemetry: PumpTelemetry | None = None
    features: dict[str, float] | None = None


class AnomalyBatchRequest(BaseModel):
    items: list[AnomalyRequest] = Field(min_length=1, max_length=50)

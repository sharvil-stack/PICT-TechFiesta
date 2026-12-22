"""Core payload models. extra="allow" so unknown fields never break the service."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict


class Core(BaseModel):
    model_config = ConfigDict(extra="allow")


class Farm(Core):
    farmId: int
    name: str = ""
    language: str | None = None
    waterSource: str | None = None


class ZoneSummary(Core):
    zoneId: int
    name: str
    crop: str
    stage: str | None = None


class ZoneList(Core):
    farmId: int
    zones: list[ZoneSummary]


class ZoneRecommendation(Core):
    zoneId: int
    name: str
    crop: str | None = None
    irrigationRequired: bool
    urgency: str | None = None
    priority: str | None = None
    requiredWaterM3: float | None = None
    runtimeMinutes: float | None = None
    plannedStart: str | None = None
    reasonCodes: list[str] = []
    explanationFacts: dict[str, Any] = {}
    executionState: str | None = None
    dataProvenance: str | None = None


class Recommendations(Core):
    farmId: int
    generatedAt: str | None = None
    zones: list[ZoneRecommendation]


class Turn(Core):
    zoneId: int
    start: str
    durationMinutes: float


class Plan(Core):
    farmId: int
    turns: list[Turn] = []


class Execution(Core):
    state: str
    valveConfirmed: bool | None = None
    targetVolumeL: float | None = None
    deliveredVolumeL: float | None = None
    fault: str | None = None


class ZoneStatus(Core):
    zoneId: int
    name: str
    soilLayers: list[dict[str, Any]] = []
    execution: Execution
    lastUpdated: str | None = None
    dataProvenance: str | None = None


class Explain(Core):
    zoneId: int
    reasonCodes: list[str]
    explanationFacts: dict[str, Any] = {}


class Budget(Core):
    farmId: int
    availableM3: float
    usedM3: float


class WhatIfResult(Core):
    farmId: int
    budgetPercent: float
    result: dict[str, Any]
    reasonCodes: list[str] = []


class SwapResponse(Core):
    zoneId: int
    alternatives: list[dict[str, Any]]


class Ack(Core):
    accepted: bool = True


class Alerts(Core):
    farmId: int
    alerts: list[dict[str, Any]] = []


class History(Core):
    zoneId: int
    events: list[dict[str, Any]] = []


class CommandResult(Core):
    zoneId: int
    state: str


class WeeklyStats(Core):
    farmId: int
    weekStart: str
    waterUsedM3: float
    dataProvenance: str | None = None


class Readings(Core):
    zoneId: int
    intervalMinutes: float = 10
    readings: list[dict[str, Any]] = []

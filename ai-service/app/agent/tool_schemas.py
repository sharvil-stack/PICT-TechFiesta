"""Strict argument models; the JSON schemas sent to the LLM are generated from them."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Args(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NoArgs(Args):
    pass


class ZoneArg(Args):
    zone: str | None = Field(None, description="Zone id or crop name, e.g. '2' or 'onion'")


class HistoryArgs(ZoneArg):
    days: int = Field(7, ge=1, le=60)


class WhatIfArgs(Args):
    budgetPercent: float = Field(ge=0, le=100, description="Water available as a percent of normal")


class MLArgs(ZoneArg):
    model: Literal["soil_moisture", "water_demand", "sensor_anomaly"]


class RainArgs(ZoneArg):
    rainMm: float = Field(ge=0, le=500)


class StartArgs(ZoneArg):
    durationMinutes: float | None = Field(None, gt=0, le=480)


class SwapArgs(ZoneArg):
    unavailableAt: str | None = Field(None, description="Time the farmer cannot manage")


TOOLS: dict[str, tuple[type[Args], str]] = {
    "get_farm_overview": (NoArgs, "List the farm and its zones."),
    "get_today_plan": (ZoneArg, "Today's irrigation need, start time and pump duration."),
    "explain_recommendation": (ZoneArg, "Reasons for the current recommendation."),
    "get_zone_status": (ZoneArg, "Live execution state and metered volume of a zone."),
    "get_water_budget": (NoArgs, "Available and used water."),
    "run_what_if": (WhatIfArgs, "Simulate a different water budget."),
    "get_alerts": (NoArgs, "Faults and sensor alerts."),
    "get_irrigation_history": (HistoryArgs, "Past metered irrigation."),
    "get_ml_estimate": (MLArgs, "Advisory ML estimate or sensor health check."),
    "get_weekly_report": (NoArgs, "Weekly water report."),
    "report_rain": (RainArgs, "Record rain the farmer observed, in millimetres."),
    "propose_swap_turn": (SwapArgs, "Propose another irrigation slot. Needs farmer confirmation."),
    "propose_start_irrigation": (StartArgs, "Propose starting a zone. Needs farmer confirmation."),
    "stop_irrigation": (ZoneArg, "Stop irrigation immediately."),
}
READ_TOOLS = {n for n in TOOLS if n.startswith(("get_", "explain_", "run_"))}


def declarations() -> list[dict]:
    out = []
    for name, (model, description) in TOOLS.items():
        schema = model.model_json_schema()
        schema.pop("title", None)
        for prop in schema.get("properties", {}).values():
            prop.pop("title", None)
            prop.pop("default", None)
            options = prop.pop("anyOf", None)  # "string | null" -> "string": optional is already "not required"
            if options:
                prop.update(next((o for o in options if o.get("type") != "null"), {}))
        out.append({"name": name, "description": description, "parameters": schema})
    return out

"""Regenerate contracts/openapi.yaml and contracts/fixtures/*.json from the mock core and schemas.

Run `python scripts/export_contract.py` after changing the mock core or app/core/schemas.py.
tests/test_contract.py fails when these files are stale.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import yaml
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.core import endpoints as ep  # noqa: E402
from app.core import schemas as s  # noqa: E402
from mock_core.app import create_app  # noqa: E402
from mock_core.state import IST, State  # noqa: E402

FIXED = datetime(2026, 12, 17, 16, 5, tzinfo=IST)
TOKEN = "11111111-1111-4111-8111-111111111111"

# (name, method, path template, request, response model, params, summary)
CALLS = [
    ("farm", "get", ep.FARM, None, s.Farm, {"farmId": 1}, "Farm profile, language preference, water source"),
    ("zones", "get", ep.ZONES, None, s.ZoneList, {"farmId": 1}, "Zones with crop and stage"),
    ("zone_status", "get", ep.ZONE_STATUS, None, s.ZoneStatus, {"zoneId": 1}, "Live zone status"),
    ("recommendations", "get", ep.RECOMMENDATIONS, None, s.Recommendations, {"farmId": 1}, "Per-zone recommendation"),
    ("plan", "get", ep.PLAN + "?days=3", None, s.Plan, {"farmId": 1}, "Scheduled turns inside power windows"),
    ("explain", "get", ep.EXPLAIN, None, s.Explain, {"zoneId": 1}, "Reason codes and facts"),
    ("budget", "get", ep.BUDGET, None, s.Budget, {"farmId": 1}, "Available and used water"),
    ("whatif", "post", ep.WHATIF, {"farmId": 1, "scenario": "WATER_BUDGET", "budgetPercent": 50, "horizonDays": 3},
     s.WhatIfResult, {}, "Water-budget what-if"),
    ("swap_request", "post", ep.SWAP_REQUEST, {"zoneId": 1, "confirmationToken": TOKEN, "unavailableAt": "23:00"},
     s.SwapResponse, {}, "Propose a turn swap; returns alternatives"),
    ("rain_report", "post", ep.RAIN_REPORT, {"farmId": 1, "zoneId": None, "rainMm": 10, "source": "farmer"},
     s.Ack, {}, "Farmer-reported rain"),
    ("alerts", "get", ep.ALERTS, None, s.Alerts, {"farmId": 1}, "Faults and sensor alerts"),
    ("history", "get", ep.HISTORY + "?days=7", None, s.History, {"zoneId": 1}, "Past events with metered volume"),
    ("command_stop", "post", ep.COMMANDS, {"zoneId": 1, "action": "STOP"}, s.CommandResult, {}, "START or STOP"),
    ("weekly_stats", "get", ep.WEEKLY_STATS + "?weekStart=2026-12-10", None, s.WeeklyStats, {"farmId": 1},
     "Weekly statistics"),
    ("readings", "get", ep.READINGS + "?hours=2", None, s.Readings, {"zoneId": 1}, "Recent sensor readings"),
]


def main() -> None:
    state = State(clock=lambda: FIXED)
    client = TestClient(create_app(state))
    fixtures = ROOT / "contracts" / "fixtures"
    fixtures.mkdir(parents=True, exist_ok=True)
    # A running zone, for the "never say delivered while RUNNING" fixture.
    running = State(clock=lambda: FIXED)
    running.command(1, "START", 267, TOKEN)
    running.clock = lambda: FIXED.replace(minute=6)
    running_json = TestClient(create_app(running)).get(ep.ZONE_STATUS.format(zoneId=1)).json()
    (fixtures / "zone_status_running.json").write_text(json.dumps(running_json, indent=2) + "\n")
    paths: dict = {}
    components: dict = {}
    for name, method, template, body, model, params, summary in CALLS:
        url = template.format(**params)
        response = client.request(method.upper(), url, json=body)
        assert response.status_code == 200, (name, response.text)
        (fixtures / f"{name}.json").write_text(json.dumps(response.json(), indent=2, ensure_ascii=False) + "\n")
        schema = model.model_json_schema(ref_template="#/components/schemas/{model}")
        components.update(schema.pop("$defs", {}))
        components[model.__name__] = schema
        op = {"summary": summary, "responses": {"200": {"description": "OK", "content": {"application/json": {
            "schema": {"$ref": f"#/components/schemas/{model.__name__}"}, "example": response.json()}}},
            "409": {"description": "Rejected by a safety rule: {code, message, reasonCodes[]}"}}}
        if body is not None:
            op["requestBody"] = {"content": {"application/json": {"example": body}}}
        route = template.split("?")[0]
        op["parameters"] = [{"name": k, "in": "path", "required": True, "schema": {"type": "integer"}}
                            for k in params if "{" + k + "}" in route]
        paths.setdefault(route, {})[method] = op
    paths[ep.SWAP_CONFIRM] = {"post": {"summary": "Confirm a swap (ADDED BY AI SERVICE, see ASSUMPTIONS.md)",
                                       "requestBody": {"content": {"application/json": {"example": {
                                           "zoneId": 1, "alternativeId": "abc12345", "confirmationToken": TOKEN}}}},
                                       "responses": {"200": {"description": "OK"}, "409": {"description": "Rejected"}}}}
    paths[ep.INGEST] = {"post": {"summary": "Ingest sensor readings (used by the simulator)",
                                 "requestBody": {"content": {"application/json": {"example": {
                                     "zoneId": 1, "readings": [{"ts": "2026-12-17T16:00:00+05:30", "sensorId": "S1",
                                                                 "soilMoisturePct": 71.2}]}}}},
                                 "responses": {"200": {"description": "OK"}}}}
    spec = {"openapi": "3.1.0", "info": {"title": "Paali core API (proposed v0)", "version": "0.1.0",
            "description": "Generated by scripts/export_contract.py. Units are in field names. "
                           "POST /api/irrigation/commands with START needs confirmationToken."},
            "paths": dict(sorted(paths.items())), "components": {"schemas": components}}
    (ROOT / "contracts" / "openapi.yaml").write_text(yaml.safe_dump(spec, sort_keys=False, allow_unicode=True))
    print(f"wrote {len(CALLS)} fixtures and contracts/openapi.yaml")


if __name__ == "__main__":
    main()

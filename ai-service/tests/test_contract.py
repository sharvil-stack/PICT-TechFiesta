from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from app.core import schemas as s

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "contracts" / "fixtures"
MODELS = {"farm": s.Farm, "zones": s.ZoneList, "zone_status": s.ZoneStatus, "zone_status_running": s.ZoneStatus,
          "recommendations": s.Recommendations, "plan": s.Plan, "explain": s.Explain, "budget": s.Budget,
          "whatif": s.WhatIfResult, "swap_request": s.SwapResponse, "rain_report": s.Ack, "alerts": s.Alerts,
          "history": s.History, "command_stop": s.CommandResult, "weekly_stats": s.WeeklyStats,
          "readings": s.Readings}


@pytest.mark.parametrize("name", sorted(MODELS))
def test_fixture_parses_and_tolerates_extra_fields(name):
    data = json.loads((FIXTURES / f"{name}.json").read_text())
    MODELS[name].model_validate(data)
    MODELS[name].model_validate({**data, "someFutureField": [1, 2]})


def test_every_fixture_is_covered():
    assert {p.stem for p in FIXTURES.glob("*.json")} == set(MODELS)


def test_running_fixture_is_not_delivered():
    e = json.loads((FIXTURES / "zone_status_running.json").read_text())["execution"]
    assert e["state"] == "RUNNING" and e["valveConfirmed"] and 0 < e["deliveredVolumeL"] < e["targetVolumeL"]


def test_contract_files_are_fresh(tmp_path):
    """Regenerating must give identical files (mock core, schemas and contract stay consistent)."""
    before = {p.name: p.read_text() for p in [*FIXTURES.glob("*.json"), ROOT / "contracts" / "openapi.yaml"]}
    subprocess.run([sys.executable, str(ROOT / "scripts" / "export_contract.py")], check=True, capture_output=True)
    after = {p.name: p.read_text() for p in [*FIXTURES.glob("*.json"), ROOT / "contracts" / "openapi.yaml"]}
    assert before == after


def test_openapi_lists_every_endpoint():
    from app.core import endpoints as ep
    spec = yaml.safe_load((ROOT / "contracts" / "openapi.yaml").read_text())
    expected = {v for k, v in vars(ep).items() if k.isupper()}
    assert expected <= set(spec["paths"]) and spec["openapi"].startswith("3.1")

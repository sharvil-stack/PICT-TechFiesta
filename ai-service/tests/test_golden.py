from __future__ import annotations

import json
from pathlib import Path

import pytest

FILES = sorted((Path(__file__).resolve().parent.parent / "contracts" / "golden").glob("*.json"))


def test_three_scenarios_exist():
    assert {f.stem for f in FILES} == {"sugarcane_drip", "onion_furrow", "sugarcane_heavy_rain"}


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_vectors_are_physically_sane(path):
    days = json.loads(path.read_text())["daily"]
    assert len(days) >= 60
    for d in days:
        assert 0 <= d["ks"] <= 1 and d["depletionMm"] >= -1e-6 and d["tawMm"] > 0 and d["etcAdjMm"] <= d["etcMm"] + 1e-6


def test_heavy_rain_causes_deep_percolation():
    days = json.loads((FILES[0].parent / "sugarcane_heavy_rain.json").read_text())["daily"]
    assert sum(d["deepPercolationMm"] for d in days[15:19]) > 20

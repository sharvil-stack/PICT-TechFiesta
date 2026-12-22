from __future__ import annotations

from typing import Any

import yaml

from app.config import ROOT


def load_thresholds() -> dict[str, Any]:
    return yaml.safe_load((ROOT / "config" / "ml_thresholds.yaml").read_text(encoding="utf-8"))

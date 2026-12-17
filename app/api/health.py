from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from app.api.deps import Services, services

router = APIRouter()


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready")
async def ready(s: Services = Depends(services)) -> dict[str, Any]:
    core = await s.core.reachable()
    models = {n: n in s.ml.registry.models for n in ("soil_moisture", "water_demand", "sensor_anomaly")}
    c = s.settings
    return {"ready": core and all(models.values()), "coreReachable": core, "mockCore": c.mock_core,
            "models": models, "modelErrors": s.ml.registry.errors,
            "providers": {"llm": c.llm_provider, "stt": c.stt_provider, "tts": c.tts_provider}}

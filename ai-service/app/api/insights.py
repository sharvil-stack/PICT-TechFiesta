from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends

from app.api.deps import Services, services

router = APIRouter(prefix="/v1/insights")
Lang = Literal["mr", "hi", "en"]


@router.get("/zone")
async def zone(farmId: int, zoneId: int, language: Lang = "en", s: Services = Depends(services)) -> dict[str, Any]:
    """Four plain-language cards for one plot: advice, soil forecast, water estimate, sensor health."""
    return await s.insights.zone(farmId, zoneId, language)


@router.get("/week")
async def week(farmId: int, language: Lang = "en", s: Services = Depends(services)) -> dict[str, Any]:
    return await s.insights.week(farmId, language)

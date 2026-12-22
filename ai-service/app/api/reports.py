from __future__ import annotations

from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.deps import Services, services

router = APIRouter(prefix="/v1/reports")


class WeeklyRequest(BaseModel):
    farmId: int
    language: Literal["mr", "hi", "en"] = "mr"
    weekStart: date | None = None


@router.post("/weekly")
async def weekly(req: WeeklyRequest, s: Services = Depends(services)) -> dict[str, Any]:
    return await s.reports.weekly(req.farmId, req.language,
                                  req.weekStart.isoformat() if req.weekStart else None)

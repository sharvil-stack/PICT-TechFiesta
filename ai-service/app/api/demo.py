from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse

from app.api.deps import Services, services
from app.api.errors import ServiceError
from app.config import ROOT

router = APIRouter()


@router.get("/demo")
async def demo() -> FileResponse:
    return FileResponse(ROOT / "app" / "static" / "demo.html")


@router.get("/v1/demo/zones")
async def zones(farmId: int = 1, s: Services = Depends(services)) -> dict[str, Any]:
    items = await s.core.zones(farmId)
    return {"zones": [{**z, "status": await s.core.zone_status(z["zoneId"])} for z in items]}


@router.get("/v1/demo/zone-status")
async def zone_status(zoneId: int, farmId: int = 1, s: Services = Depends(services)) -> dict[str, Any]:
    if zoneId not in {z["zoneId"] for z in await s.core.zones(farmId)}:
        raise ServiceError("NOT_FOUND", "That zone is not part of this farm.", 404)
    return await s.core.zone_status(zoneId)

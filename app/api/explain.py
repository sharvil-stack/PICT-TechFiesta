from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.deps import Services, services
from app.api.errors import ServiceError
from app.i18n import units as u

router = APIRouter(prefix="/v1/explain")


class ExplainRequest(BaseModel):
    farmId: int
    zoneId: int
    language: Literal["mr", "hi", "en"] = "mr"


@router.post("/recommendation")
async def explain(req: ExplainRequest, s: Services = Depends(services)) -> dict[str, Any]:
    if req.zoneId not in {z["zoneId"] for z in await s.core.zones(req.farmId)}:
        raise ServiceError("NOT_FOUND", "That zone is not part of this farm.", 404)
    data = await s.core.explain(req.zoneId)
    reasons = [u.reason(c, req.language, data.get("explanationFacts")) for c in data["reasonCodes"]]
    return {"zoneId": req.zoneId, "language": req.language, "reasonCodes": data["reasonCodes"],
            "reasons": reasons, "text": " ".join(reasons), "facts": data.get("explanationFacts", {}),
            "dataProvenance": data.get("dataProvenance")}

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict

from app.api.deps import Services, services

router = APIRouter(prefix="/v1")


class ConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sessionId: str
    actionId: str
    decision: Literal["confirm", "cancel"]


@router.post("/chat/confirm")
async def confirm(req: ConfirmRequest, s: Services = Depends(services)) -> dict[str, Any]:
    return await s.agent.confirm(req.sessionId, req.actionId, req.decision == "confirm")

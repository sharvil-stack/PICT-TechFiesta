from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import Services, services
from app.api.errors import ServiceError

router = APIRouter(prefix="/v1")
Language = Literal["auto", "mr", "hi", "en"]
SESSION_ID = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_\-]+$")


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sessionId: str = SESSION_ID
    farmId: int
    zoneId: int | None = None
    language: Language = "auto"
    message: str = Field(min_length=1, max_length=4000)
    channel: Literal["text", "voice"] = "text"


@router.post("/chat")
async def chat(req: ChatRequest, s: Services = Depends(services)) -> dict[str, Any]:
    return await s.agent.chat(req.sessionId, req.farmId, req.message, req.language, req.zoneId)


@router.get("/sessions/{session_id}")
async def get_session(session_id: str, s: Services = Depends(services)) -> dict[str, Any]:
    if s.settings.app_env != "dev":
        raise ServiceError("NOT_FOUND", "Not found", 404)
    found = [s.agent.store.get(k) for k in s.agent.store.keys_for(session_id)]
    return {"sessions": [x.model_dump(exclude={"key": True, "pending": {"token"}}) for x in found if x]}


@router.delete("/sessions/{session_id}")
async def delete_session(session_id: str, s: Services = Depends(services)) -> dict[str, int]:
    if s.settings.app_env != "dev":
        raise ServiceError("NOT_FOUND", "Not found", 404)
    keys = s.agent.store.keys_for(session_id)
    for k in keys:
        s.agent.store.delete(k)
    return {"deleted": len(keys)}

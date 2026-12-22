from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, File, Form, UploadFile
from pydantic import BaseModel, Field

from app.api.deps import Services, services
from app.api.errors import ServiceError

router = APIRouter(prefix="/v1/voice")
Language = Literal["auto", "mr", "hi", "en"]


async def _read(audio: UploadFile, s: Services) -> bytes:
    return await audio.read(int(s.settings.max_audio_mb * 1024 * 1024) + 1)


@router.post("/ask")
async def ask(audio: UploadFile = File(...), sessionId: str = Form(..., pattern=r"^[A-Za-z0-9_\-]{1,64}$"),
              farmId: int = Form(...), zoneId: int | None = Form(None), language: Language = Form("auto"),
              returnAudio: bool = Form(True), s: Services = Depends(services)) -> dict[str, Any]:
    transcript, detected = await s.voice.transcribe(await _read(audio, s), language)
    chat_language = language if language != "auto" else (detected or "auto")
    result = await s.agent.chat(sessionId, farmId, transcript, chat_language, zoneId)
    spoken = await s.voice.speak(result["reply"], result["language"]) if returnAudio else None
    return {**result, "transcript": transcript, "detectedLanguage": detected, "audio": spoken,
            "degraded": result["degraded"] or (returnAudio and spoken is None)}


@router.post("/stt")
async def stt(audio: UploadFile = File(...), language: Language = Form("auto"),
              s: Services = Depends(services)) -> dict[str, Any]:
    transcript, detected = await s.voice.transcribe(await _read(audio, s), language)
    return {"transcript": transcript, "detectedLanguage": detected}


class TTSRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1500)
    language: Literal["mr", "hi", "en"]


@router.post("/tts")
async def tts(req: TTSRequest, s: Services = Depends(services)) -> dict[str, Any]:
    spoken = await s.voice.speak(req.text, req.language)
    if spoken is None:
        raise ServiceError("TTS_FAILED", "Speech is unavailable; show the text instead.", 503)
    return {"audio": spoken}

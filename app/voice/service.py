"""Speech pipeline with a daily budget guard and audio cache."""
from __future__ import annotations

import base64
import logging
from datetime import date
from typing import Any

from app.api.errors import ServiceError
from app.config import Settings
from app.voice import audio
from app.voice.base import STTError, STTProvider, TTSError, TTSProvider
from app.voice.cache import AudioCache
from app.voice.normalize import normalize

log = logging.getLogger(__name__)


class VoiceService:
    def __init__(self, settings: Settings, stt: STTProvider, tts: TTSProvider) -> None:
        self.s, self.stt, self.tts = settings, stt, tts
        self.cache = AudioCache(settings.audio_cache_dir, settings.audio_cache_mb)
        self.day, self.spent = date.today(), 0.0

    def _affordable(self, cost: float) -> bool:
        if date.today() != self.day:
            self.day, self.spent = date.today(), 0.0
        return self.spent + cost <= self.s.voice_daily_budget_inr

    async def transcribe(self, data: bytes, language: str) -> tuple[str, str | None]:
        wav, seconds = audio.prepare(data, self.s.max_audio_mb, self.s.max_audio_seconds)
        cost = seconds / 60 * self.s.stt_inr_per_minute if self.stt.name == "sarvam" else 0.0
        if not self._affordable(cost):
            raise ServiceError("STT_FAILED", "Daily voice budget is used up. Please type instead.", 429)
        try:
            text, found = await self.stt.transcribe(wav, None if language == "auto" else language)
        except STTError as e:
            log.warning("%s", e)
            raise ServiceError("STT_FAILED", "Could not understand the audio. Please type instead.", 502) from e
        self.spent += cost
        if not text.strip():
            raise ServiceError("STT_FAILED", "No speech was heard. Please type instead.", 422)
        return text.strip(), found

    async def speak(self, text: str, language: str) -> dict[str, Any] | None:
        """None means 'text only' (provider down or budget used up)."""
        spoken = normalize(text, language)
        key = (spoken, language, self.tts.voice, self.tts.name)
        data = self.cache.get(*key)
        if data is None:
            cost = len(spoken) / 1000 * self.s.tts_inr_per_1000_chars if self.tts.name == "sarvam" else 0.0
            if not self._affordable(cost):
                log.warning("voice budget reached; returning text only")
                return None
            try:
                data = await self.tts.synthesize(spoken, language)
            except TTSError as e:
                log.warning("%s", e)
                return None
            self.spent += cost
            self.cache.put(data, *key)
        return {"format": self.tts.audio_format, "base64": base64.b64encode(data).decode(),
                "spokenText": spoken, "provider": self.tts.name}

"""Offline providers for tests and the demo."""
from __future__ import annotations

import io
import math
import struct
import wave

from app.voice.base import STTProvider, TTSProvider

CANNED = {"mr": "आज रात्री उसाला पाणी द्यायचं का?", "hi": "आज रात को गन्ने को पानी देना है क्या?",
          "en": "Do I need to water the cane tonight?"}


class MockSTT(STTProvider):
    name = "mock"

    def __init__(self, transcript: str | None = None) -> None:
        self.transcript = transcript

    async def transcribe(self, wav: bytes, language: str | None) -> tuple[str, str | None]:
        lang = language or "mr"
        return self.transcript or CANNED[lang], lang


def tone(seconds: float = 0.25, rate: int = 8000) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", int(6000 * math.sin(i * 0.35)))
                               for i in range(int(seconds * rate))))
    return buffer.getvalue()


class MockTTS(TTSProvider):
    name = "mock"
    voice = "beep"

    async def synthesize(self, text: str, language: str) -> bytes:
        return tone()

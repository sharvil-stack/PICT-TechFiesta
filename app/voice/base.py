from __future__ import annotations

LOCALE = {"mr": "mr-IN", "hi": "hi-IN", "en": "en-IN"}


class STTError(Exception):
    pass


class TTSError(Exception):
    pass


class STTProvider:
    name = "base"

    async def transcribe(self, wav: bytes, language: str | None) -> tuple[str, str | None]:
        """Return (transcript, 'mr'|'hi'|'en'|None)."""
        raise NotImplementedError


class TTSProvider:
    name = "base"
    voice = ""
    audio_format = "wav"

    async def synthesize(self, text: str, language: str) -> bytes:
        raise NotImplementedError

"""Optional local speech-to-text. Install requirements-optional.txt first. Marathi accuracy is weaker."""
from __future__ import annotations

import asyncio
import io

from app.voice.base import STTError, STTProvider


class WhisperSTT(STTProvider):
    name = "whisper_local"

    def __init__(self, size: str) -> None:
        try:
            from faster_whisper import WhisperModel
        except ImportError as e:
            raise RuntimeError("STT_PROVIDER=whisper_local needs: pip install faster-whisper") from e
        self.model = WhisperModel(size, device="cpu", compute_type="int8")  # VERIFY on your machine

    def _run(self, wav: bytes, language: str | None) -> tuple[str, str | None]:
        segments, info = self.model.transcribe(io.BytesIO(wav), language=language)
        return " ".join(s.text.strip() for s in segments), info.language

    async def transcribe(self, wav: bytes, language: str | None) -> tuple[str, str | None]:
        try:
            text, found = await asyncio.to_thread(self._run, wav, language)
        except Exception as e:
            raise STTError(f"Local speech-to-text failed ({type(e).__name__})") from e
        return text, found if found in ("mr", "hi", "en") else language

"""Free text-to-speech fallback (needs internet). pip install gTTS"""
from __future__ import annotations

import asyncio
import io

from app.voice.base import TTSError, TTSProvider


class GTTSProvider(TTSProvider):
    name = "gtts"
    voice = "default"
    audio_format = "mp3"

    def __init__(self) -> None:
        try:
            from gtts import gTTS
            from gtts.lang import tts_langs
        except ImportError as e:
            raise RuntimeError("TTS_PROVIDER=gtts needs: pip install gTTS") from e
        self._gtts, self._langs = gTTS, tts_langs()

    def _run(self, text: str, language: str) -> bytes:
        buffer = io.BytesIO()
        self._gtts(text=text, lang=language).write_to_fp(buffer)
        return buffer.getvalue()

    async def synthesize(self, text: str, language: str) -> bytes:
        if language not in self._langs:
            raise TTSError(f"gTTS has no voice for {language}")
        try:
            return await asyncio.to_thread(self._run, text, language)
        except Exception as e:
            raise TTSError(f"gTTS failed ({type(e).__name__})") from e

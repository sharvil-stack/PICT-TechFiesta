"""Free text-to-speech with Microsoft Edge voices (no key, needs internet). Supports en-IN, hi-IN and mr-IN."""
from __future__ import annotations

from app.voice.base import TTSError, TTSProvider


class EdgeTTS(TTSProvider):
    name = "edge"
    voice = "edge"
    audio_format = "mp3"

    def __init__(self, voices: dict[str, str]) -> None:
        import edge_tts
        self._edge, self.voices = edge_tts, voices
        self.voice = "|".join(sorted(voices.values()))

    async def synthesize(self, text: str, language: str) -> bytes:
        try:
            audio = b""
            async for chunk in self._edge.Communicate(text, self.voices[language]).stream():
                if chunk["type"] == "audio":
                    audio += chunk["data"]
        except Exception as e:  # network or service errors from the edge-tts library
            raise TTSError(f"Edge TTS failed ({type(e).__name__})") from e
        if not audio:
            raise TTSError("Edge TTS returned no audio")
        return audio

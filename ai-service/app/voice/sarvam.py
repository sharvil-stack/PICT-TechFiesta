"""Sarvam AI speech adapters. All Sarvam specifics stay here (docs.sarvam.ai, checked Dec 2026)."""
from __future__ import annotations

import base64

import httpx

from app.voice.audio import sniff
from app.voice.base import LOCALE, STTError, STTProvider, TTSError, TTSProvider

HEADER = "api-subscription-key"


class SarvamSTT(STTProvider):
    name = "sarvam"

    def __init__(self, api_key: str, base_url: str, model: str) -> None:
        self.model = model
        self.http = httpx.AsyncClient(base_url=base_url, timeout=20, headers={HEADER: api_key})

    async def transcribe(self, wav: bytes, language: str | None) -> tuple[str, str | None]:
        data = {"model": self.model, "mode": "transcribe",
                "language_code": LOCALE.get(language or "", "unknown")}  # VERIFY: 'unknown' = auto
        try:
            r = await self.http.post("/speech-to-text", data=data,
                                     files={"file": (f"audio.{sniff(wav) or 'wav'}", wav, "audio/wav")})
            r.raise_for_status()
            body = r.json()
            code = (body.get("language_code") or "")[:2]
            return body["transcript"], code if code in LOCALE else language
        except (httpx.HTTPError, KeyError, ValueError) as e:
            raise STTError(f"Sarvam speech-to-text failed ({type(e).__name__})") from e


class SarvamTTS(TTSProvider):
    name = "sarvam"
    audio_format = "mp3"

    def __init__(self, api_key: str, base_url: str, model: str, speaker: str, sample_rate: int) -> None:
        self.model, self.voice, self.sample_rate = model, speaker, sample_rate
        self.http = httpx.AsyncClient(base_url=base_url, timeout=20, headers={HEADER: api_key})

    async def synthesize(self, text: str, language: str) -> bytes:
        body = {"text": text[:2500], "language_code": LOCALE[language], "model": self.model,
                "speaker": self.voice, "speech_sample_rate": self.sample_rate, "output_audio_codec": "mp3"}
        try:
            r = await self.http.post("/text-to-speech", json=body)
            r.raise_for_status()
            return base64.b64decode(r.json()["audios"][0])
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as e:
            raise TTSError(f"Sarvam text-to-speech failed ({type(e).__name__})") from e

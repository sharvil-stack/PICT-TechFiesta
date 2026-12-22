"""Groq Whisper speech-to-text (OpenAI-compatible /audio/transcriptions). Free tier available."""
from __future__ import annotations

import httpx

from app.voice.audio import sniff
from app.voice.base import STTError, STTProvider

NAMES = {"english": "en", "hindi": "hi", "marathi": "mr"}
MIME = {"wav": "audio/wav", "webm": "audio/webm", "ogg": "audio/ogg", "mp3": "audio/mpeg", "m4a": "audio/mp4"}


# Whisper spells rare words better when it has seen them. This steers Marathi/Hindi/English farm talk.
HINT = ("शेतकरी सिंचाई बातचीत. एकर, गुंठा, हेक्टर, टमाटर, टोमॅटो, कांदा, प्याज, ऊस, गन्ना, गहू, गेहूं, कापूस, सोयाबीन, "
        "ठिबक, ड्रिप, पंप, प्लॉट, काळी माती, लाल माती. Farm talk: acre, guntha, hectare, tomato, onion, sugarcane, pump, plot, drip.")


class GroqSTT(STTProvider):
    name = "groq"

    def __init__(self, api_key: str, base_url: str, model: str) -> None:
        self.model = model
        self.http = httpx.AsyncClient(base_url=base_url, timeout=30, headers={"Authorization": f"Bearer {api_key}"})

    async def transcribe(self, wav: bytes, language: str | None) -> tuple[str, str | None]:
        kind = sniff(wav) or "wav"
        data = {"model": self.model, "response_format": "verbose_json", "temperature": "0", "prompt": HINT}
        if language:
            data["language"] = language  # ISO 639-1; leave out to auto-detect
        try:
            r = await self.http.post("/audio/transcriptions", data=data,
                                     files={"file": (f"audio.{kind}", wav, MIME[kind])})
            r.raise_for_status()
            body = r.json()
            found = NAMES.get(str(body.get("language", "")).lower(), language)
            return body["text"], found
        except (httpx.HTTPError, KeyError, ValueError) as e:
            raise STTError(f"Groq speech-to-text failed ({type(e).__name__})") from e

    async def check(self) -> tuple[bool, str]:
        """Is the key accepted? (Lists models; costs nothing.)"""
        try:
            r = await self.http.get("/models", timeout=10)
        except httpx.HTTPError as e:
            return False, f"cannot reach Groq ({type(e).__name__})"
        if r.status_code == 200:
            return True, f"key accepted, model {self.model}"
        return False, f"HTTP {r.status_code}: {r.text[:160]}"

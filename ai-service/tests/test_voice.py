from __future__ import annotations

import base64
import io
import shutil
import wave

import httpx
import pytest
import respx

from app.api.errors import ServiceError
from app.config import Settings
from app.voice import audio
from app.voice.base import STTError, TTSError
from app.voice.cache import AudioCache
from app.voice.mock import MockSTT, MockTTS, tone
from app.voice.normalize import normalize
from app.voice.sarvam import SarvamSTT, SarvamTTS
from app.voice.service import VoiceService


def wav_seconds(seconds: float) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(8000)
        w.writeframes(b"\x00\x00" * int(8000 * seconds))
    return buffer.getvalue()


# ---- normalisation ------------------------------------------------------------------------
@pytest.mark.parametrize("text,lang,expected", [
    ("Start at 22:00.", "en", "Start at ten at night."),
    ("Start at 10 pm.", "en", "Start at ten at night."),
    ("Start at 6:30 am.", "en", "Start at six 30 in the morning."),
    ("It needs 53.3 m3 and 12 mm.", "en", "It needs 53.3 cubic metres and 12 millimetres."),
    ("Usable water 79%.", "en", "Usable water 79 percent."),
    ("**Bold** [link](http://x.y) 💧 text", "en", "Bold link text"),
    ("आज 22:00 वाजता", "mr", "आज रात्री दहा वाजता"),
    ("रात्री 10 वाजता पाणी", "mr", "रात्री दहा वाजता पाणी"),
    ("सकाळी 6:30 वाजता", "mr", "सकाळी सहा वाजून 30 मिनिटांनी"),
    ("पावसाचा अंदाज 6 मिमी, 40%", "mr", "पावसाचा अंदाज 6 मिलीमीटर, 40 टक्के"),
    ("53.3 m3", "mr", "53.3 घनमीटर"),
    ("रात 10 बजे पानी", "hi", "रात दस बजे पानी"),
    ("आज 22:00", "hi", "आज रात दस बजे"),
    ("बारिश 6 मिमी", "hi", "बारिश 6 मिलीमीटर"),
    ("अगले 5 m3", "hi", "अगले 5 घनमीटर"),
    ("दुपारी 2 वाजता", "mr", "दुपारी दोन वाजता"),
    ("शाम 6 बजे", "hi", "शाम छह बजे"),
    ("12 am", "en", "twelve at night"),
    ("Total 4.0 m3", "en", "Total 4 cubic metres"),
])
def test_normalisation(text, lang, expected):
    assert normalize(text, lang) == expected


# ---- audio ------------------------------------------------------------------------------------
def test_audio_validation():
    assert audio.prepare(wav_seconds(2), 5, 30)[1] == pytest.approx(2)
    with pytest.raises(ServiceError) as e:
        audio.prepare(b"", 5, 30)
    assert e.value.code == "VALIDATION_ERROR"
    with pytest.raises(ServiceError) as e:
        audio.prepare(b"x" * 100, 5, 30)
    assert e.value.status == 415
    with pytest.raises(ServiceError, match="longer than 30"):
        audio.prepare(wav_seconds(31), 5, 30)
    with pytest.raises(ServiceError, match="larger than"):
        audio.prepare(wav_seconds(5), 0.01, 30)
    with pytest.raises(ServiceError, match="cannot be read"):
        audio.prepare(b"RIFF\x00\x00\x00\x00WAVEjunk", 5, 30)


@pytest.mark.parametrize("head,kind", [(b"\x1aE\xdf\xa3", "webm"), (b"OggS", "ogg"), (b"ID3\x04", "mp3"),
                                       (b"\xff\xfb\x90\x00", "mp3"), (b"\x00\x00\x00\x18ftypM4A ", "m4a")])
def test_sniff_formats(head, kind):
    assert audio.sniff(head + b"\x00" * 20) == kind


def test_missing_ffmpeg_falls_back_to_raw_audio_with_size_limit(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda name: None)
    raw = b"\x1aE\xdf\xa3" + b"\x00" * 50
    assert audio.prepare(raw, 5, 30) == (raw, 0.0)
    with pytest.raises(ServiceError, match="larger than"):
        audio.prepare(raw, 0.00001, 30)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed here")
def test_ffmpeg_converts_mp3_and_rejects_garbage(tmp_path):
    import subprocess
    src = tmp_path / "a.wav"
    src.write_bytes(wav_seconds(1))
    out = tmp_path / "a.mp3"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), str(out)], check=True)
    wav, seconds = audio.prepare(out.read_bytes(), 5, 30)
    assert wav[:4] == b"RIFF" and 0.5 < seconds < 2
    with pytest.raises(ServiceError):
        audio.prepare(b"\x1aE\xdf\xa3" + b"garbage" * 20, 5, 30)


# ---- cache and budget --------------------------------------------------------------------------
def test_cache_hit_and_size_cap(tmp_path):
    c = AudioCache(tmp_path, cap_mb=1)
    assert c.get("a", "mr") is None
    c.put(b"x" * 600_000, "a", "mr")
    c.put(b"y" * 600_000, "b", "mr")
    assert c.get("a", "mr") is None and c.get("b", "mr") is not None  # oldest evicted


async def test_speak_caches_and_normalises(tmp_path):
    calls = []

    class Counting(MockTTS):
        async def synthesize(self, text, language):
            calls.append(text)
            return await super().synthesize(text, language)
    v = VoiceService(Settings(_env_file=None, audio_cache_dir=tmp_path), MockSTT(), Counting())
    first = await v.speak("Start at 22:00", "en")
    again = await v.speak("Start at 22:00", "en")
    assert calls == ["Start at ten at night"] and first["base64"] == again["base64"]
    assert base64.b64decode(first["base64"])[:4] == b"RIFF"


async def test_tts_failure_returns_text_only(tmp_path):
    class Broken(MockTTS):
        async def synthesize(self, text, language):
            raise TTSError("down")
    v = VoiceService(Settings(_env_file=None, audio_cache_dir=tmp_path), MockSTT(), Broken())
    assert await v.speak("hello", "en") is None


async def test_voice_budget_guard(tmp_path):
    class Paid(MockTTS):
        name = "sarvam"
    cfg = Settings(_env_file=None, audio_cache_dir=tmp_path, voice_daily_budget_inr=0.01)
    v = VoiceService(cfg, MockSTT(), Paid())
    assert await v.speak("x" * 500, "en") is None  # 500 chars costs ~1 INR
    v.spent = 0
    cfg2 = Settings(_env_file=None, audio_cache_dir=tmp_path, voice_daily_budget_inr=50)
    assert await VoiceService(cfg2, MockSTT(), Paid()).speak("hi", "en") is not None


async def test_stt_budget_and_failure(tmp_path):
    class Paid(MockSTT):
        name = "sarvam"

    class Broken(MockSTT):
        async def transcribe(self, wav, language):
            raise STTError("down")
    cfg = Settings(_env_file=None, audio_cache_dir=tmp_path, voice_daily_budget_inr=0.0001)
    with pytest.raises(ServiceError, match="budget"):
        await VoiceService(cfg, Paid(), MockTTS()).transcribe(wav_seconds(10), "en")
    with pytest.raises(ServiceError) as e:
        await VoiceService(Settings(_env_file=None, audio_cache_dir=tmp_path), Broken(), MockTTS()).transcribe(
            wav_seconds(1), "en")
    assert e.value.code == "STT_FAILED" and "type" in e.value.message
    with pytest.raises(ServiceError, match="No speech"):
        await VoiceService(Settings(_env_file=None, audio_cache_dir=tmp_path), MockSTT(" "), MockTTS()).transcribe(
            wav_seconds(1), "en")


# ---- Sarvam adapters with mocked HTTP --------------------------------------------------------------
@respx.mock
async def test_sarvam_stt_request_and_parse():
    route = respx.post("https://api.sarvam.ai/speech-to-text").mock(
        return_value=httpx.Response(200, json={"transcript": "नमस्कार", "language_code": "mr-IN"}))
    stt = SarvamSTT("key123", "https://api.sarvam.ai", "saaras:v4")
    assert await stt.transcribe(wav_seconds(1), "mr") == ("नमस्कार", "mr")
    req = route.calls[0].request
    assert req.headers["api-subscription-key"] == "key123" and b"saaras:v4" in req.content
    assert b"mr-IN" in req.content and b"audio.wav" in req.content


@respx.mock
async def test_sarvam_stt_errors():
    respx.post("https://api.sarvam.ai/speech-to-text").mock(return_value=httpx.Response(429))
    with pytest.raises(STTError):
        await SarvamSTT("k", "https://api.sarvam.ai", "m").transcribe(wav_seconds(1), None)
    respx.post("https://api.sarvam.ai/speech-to-text").mock(return_value=httpx.Response(200, json={"nope": 1}))
    with pytest.raises(STTError):
        await SarvamSTT("k", "https://api.sarvam.ai", "m").transcribe(wav_seconds(1), None)


@respx.mock
async def test_sarvam_tts_request_and_parse():
    audio_b64 = base64.b64encode(tone()).decode()
    route = respx.post("https://api.sarvam.ai/text-to-speech").mock(
        return_value=httpx.Response(200, json={"audios": [audio_b64]}))
    tts = SarvamTTS("key123", "https://api.sarvam.ai", "bulbul:v3", "shubh", 22050)
    assert (await tts.synthesize("नमस्कार", "mr"))[:4] == b"RIFF"
    body = route.calls[0].request.content.decode()
    assert '"language_code":"mr-IN"' in body.replace(" ", "") and "shubh" in body
    respx.post("https://api.sarvam.ai/text-to-speech").mock(return_value=httpx.Response(500))
    with pytest.raises(TTSError):
        await tts.synthesize("x", "en")


# ---- endpoints ----------------------------------------------------------------------------------------
async def test_voice_ask_end_to_end_with_mock_providers(client):
    r = await client.post("/v1/voice/ask", data={"sessionId": "v1", "farmId": "1", "language": "mr"},
                          files={"audio": ("a.wav", wav_seconds(2), "audio/wav")})
    body = r.json()
    assert r.status_code == 200 and body["transcript"] == "आज रात्री उसाला पाणी द्यायचं का?"
    assert body["language"] == "mr" and "वाजता" in body["reply"] and body["toolTrace"][0]["tool"] == "get_today_plan"
    assert body["audio"]["format"] == "wav" and base64.b64decode(body["audio"]["base64"])
    assert "रात्री दहा वाजता" in body["audio"]["spokenText"]


async def test_voice_ask_without_audio_reply_and_auto_language(client):
    r = await client.post("/v1/voice/ask", data={"sessionId": "v2", "farmId": "1", "returnAudio": "false"},
                          files={"audio": ("a.wav", wav_seconds(1), "audio/wav")})
    assert r.status_code == 200 and r.json()["audio"] is None and r.json()["language"] == "mr"


async def test_voice_stt_tts_halves_and_errors(client):
    stt = await client.post("/v1/voice/stt", data={"language": "en"}, files={"audio": ("a.wav", wav_seconds(1), "audio/wav")})
    assert stt.json() == {"transcript": "Do I need to water the cane tonight?", "detectedLanguage": "en"}
    tts = await client.post("/v1/voice/tts", json={"text": "Start at 22:00", "language": "en"})
    assert tts.status_code == 200 and tts.json()["audio"]["provider"] == "mock"
    bad = await client.post("/v1/voice/stt", files={"audio": ("a.bin", b"not audio at all", "application/octet-stream")})
    assert bad.status_code == 415 and bad.json()["code"] == "VALIDATION_ERROR"
    long = await client.post("/v1/voice/stt", files={"audio": ("a.wav", wav_seconds(31), "audio/wav")})
    assert long.status_code == 422 and "30 seconds" in long.json()["message"]


async def test_voice_stop_phrase_stops_immediately(client, farm, make_app):
    app = make_app()
    app.state.services.voice.stt = MockSTT("बंद करो")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://ai") as c:
        r = (await c.post("/v1/voice/ask", data={"sessionId": "v3", "farmId": "1", "language": "hi"},
                          files={"audio": ("a.wav", wav_seconds(1), "audio/wav")})).json()
    assert [t["tool"] for t in r["toolTrace"]] == ["stop_irrigation"] and r["pendingAction"] is None


async def test_voice_tts_down_degrades_to_text(client):
    class Broken(MockTTS):
        async def synthesize(self, text, language):
            raise TTSError("down")
    client.app.state.services.voice.tts = Broken()  # type: ignore[attr-defined]
    r = (await client.post("/v1/voice/ask", data={"sessionId": "v4", "farmId": "1", "language": "en"},
                           files={"audio": ("a.wav", wav_seconds(1), "audio/wav")})).json()
    assert r["audio"] is None and r["degraded"] is True and r["reply"]


@respx.mock
async def test_groq_stt_request_and_language_mapping():
    from app.voice.groq_stt import GroqSTT
    route = respx.post("https://api.groq.com/openai/v1/audio/transcriptions").mock(
        return_value=httpx.Response(200, json={"text": "नमस्कार", "language": "marathi"}))
    stt = GroqSTT("gsk_test", "https://api.groq.com/openai/v1", "whisper-large-v3-turbo")
    assert await stt.transcribe(wav_seconds(1), None) == ("नमस्कार", "mr")
    req = route.calls[0].request
    assert req.headers["authorization"] == "Bearer gsk_test" and b"whisper-large-v3-turbo" in req.content
    assert b'name="language"' not in req.content  # auto-detect
    await stt.transcribe(wav_seconds(1), "hi")
    assert b'name="language"' in route.calls[1].request.content
    respx.post("https://api.groq.com/openai/v1/audio/transcriptions").mock(return_value=httpx.Response(401))
    with pytest.raises(STTError):
        await stt.transcribe(wav_seconds(1), None)


async def test_edge_tts_collects_audio_and_maps_errors(monkeypatch):
    import edge_tts

    from app.voice.edge_tts_provider import EdgeTTS

    seen = {}

    class Fake:
        def __init__(self, text, voice, **kw):
            seen["voice"] = voice

        async def stream(self):
            yield {"type": "WordBoundary"}
            yield {"type": "audio", "data": b"ab"}
            yield {"type": "audio", "data": b"cd"}

    monkeypatch.setattr(edge_tts, "Communicate", Fake)
    tts = EdgeTTS({"en": "e", "hi": "h", "mr": "m"})
    assert await tts.synthesize("x", "mr") == b"abcd" and seen["voice"] == "m"

    class Broken(Fake):
        async def stream(self):
            raise OSError("offline")
            yield
    monkeypatch.setattr(edge_tts, "Communicate", Broken)
    with pytest.raises(TTSError):
        await tts.synthesize("x", "en")

from __future__ import annotations

from app.config import Settings
from app.voice.base import STTProvider, TTSProvider


def make_stt(s: Settings) -> STTProvider:
    if s.stt_provider == "groq":
        from app.voice.groq_stt import GroqSTT
        return GroqSTT(s.groq_api_key.get_secret_value(), s.groq_base_url, s.groq_stt_model)
    if s.stt_provider == "sarvam":
        from app.voice.sarvam import SarvamSTT
        return SarvamSTT(s.sarvam_api_key.get_secret_value(), s.sarvam_base_url, s.sarvam_stt_model)
    if s.stt_provider == "whisper_local":
        from app.voice.whisper_local import WhisperSTT
        return WhisperSTT(s.whisper_model_size)
    from app.voice.mock import MockSTT
    return MockSTT()


def make_tts(s: Settings) -> TTSProvider:
    if s.tts_provider == "edge":
        from app.voice.edge_tts_provider import EdgeTTS
        return EdgeTTS({"en": s.edge_voice_en, "hi": s.edge_voice_hi, "mr": s.edge_voice_mr})
    if s.tts_provider == "sarvam":
        from app.voice.sarvam import SarvamTTS
        return SarvamTTS(s.sarvam_api_key.get_secret_value(), s.sarvam_base_url, s.sarvam_tts_model,
                         s.sarvam_tts_speaker, s.sarvam_sample_rate)
    if s.tts_provider == "gtts":
        from app.voice.gtts_tts import GTTSProvider
        return GTTSProvider()
    from app.voice.mock import MockTTS
    return MockTTS()

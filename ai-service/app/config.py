"""All settings. Keys are read here and nowhere else, and are never logged."""
from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


def is_placeholder(value: str) -> bool:
    return not value.strip() or value.startswith("PLACEHOLDER")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    app_env: str = "dev"
    log_level: str = "INFO"
    ai_service_api_key: SecretStr = SecretStr("")
    cors_origins: str = "http://localhost:3000,http://localhost:5173"
    default_language: Literal["mr", "hi", "en"] = "mr"

    mock_core: bool = True
    core_base_url: str = "http://localhost:8080"
    core_auth_mode: Literal["passthrough", "service_token"] = "passthrough"
    core_service_token: SecretStr = SecretStr("PLACEHOLDER_CORE_SERVICE_TOKEN")
    core_timeout_s: float = 5.0

    llm_provider: Literal["gemini", "openai", "mock"] = "mock"
    gemini_api_key: SecretStr = SecretStr("PLACEHOLDER_GEMINI_API_KEY")
    gemini_model: str = "PLACEHOLDER_MODEL_ID_CHECK_PROVIDER_DOCS"
    openai_api_key: SecretStr = SecretStr("PLACEHOLDER_OPENAI_API_KEY")
    openai_model: str = "PLACEHOLDER_MODEL_ID_CHECK_PROVIDER_DOCS"
    openai_base_url: str = "https://api.openai.com/v1"
    gemini_thinking_level: str = ""
    llm_max_output_tokens: int = 300
    llm_temperature: float = 0.2
    llm_timeout_s: float = 20.0
    llm_daily_call_limit: int = 500

    stt_provider: Literal["sarvam", "whisper_local", "mock"] = "mock"
    tts_provider: Literal["sarvam", "gtts", "mock"] = "mock"
    sarvam_api_key: SecretStr = SecretStr("PLACEHOLDER_SARVAM_API_KEY")
    sarvam_base_url: str = "https://api.sarvam.ai"
    sarvam_stt_model: str = "saaras:v4"
    sarvam_tts_model: str = "bulbul:v3"
    sarvam_tts_speaker: str = "shubh"
    sarvam_sample_rate: int = 22050
    whisper_model_size: str = "small"
    stt_inr_per_minute: float = 0.5
    tts_inr_per_1000_chars: float = 2.0
    voice_daily_budget_inr: float = 50.0
    max_audio_seconds: int = 30
    max_audio_mb: float = 5.0
    audio_cache_dir: Path = ROOT / ".cache" / "audio"
    audio_cache_mb: int = 100

    session_store: Literal["memory", "sqlite"] = "memory"
    session_db: Path = ROOT / ".cache" / "sessions.sqlite"
    session_ttl_min: int = 360
    pending_action_ttl_s: int = 120
    model_dir: Path = ROOT / "models"

    def check(self) -> None:
        """Fail fast when a real provider is selected but not configured."""
        need: list[tuple[bool, str, str]] = [
            (self.llm_provider == "gemini", "GEMINI_API_KEY", self.gemini_api_key.get_secret_value()),
            (self.llm_provider == "gemini", "GEMINI_MODEL", self.gemini_model),
            (self.llm_provider == "openai", "OPENAI_API_KEY", self.openai_api_key.get_secret_value()),
            (self.llm_provider == "openai", "OPENAI_MODEL", self.openai_model),
            ("sarvam" in (self.stt_provider, self.tts_provider), "SARVAM_API_KEY",
             self.sarvam_api_key.get_secret_value()),
            (self.core_auth_mode == "service_token" and not self.mock_core, "CORE_SERVICE_TOKEN",
             self.core_service_token.get_secret_value()),
        ]
        bad = [name for wanted, name, value in need if wanted and is_placeholder(value)]
        if bad:
            raise RuntimeError(
                f"Configuration error: fill in {', '.join(bad)} in .env, "
                "or switch the matching provider back to 'mock'.")

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    """Application settings loaded from environment variables and optional .env file."""

    model_config = SettingsConfigDict(
        env_file=(_BACKEND_ENV_FILE, ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: str = Field(default="development")
    use_fake_providers: bool = Field(default=True)
    dev_auth_enabled: bool = Field(default=True)
    public_base_url: str = Field(default="http://localhost:8080")

    # Security & Pseudonymization
    jwt_secret: str = Field(default="dev-insecure-jwt-secret-change-in-prod-32bytes")
    jwt_access_ttl_seconds: int = Field(default=3600)
    jwt_refresh_ttl_seconds: int = Field(default=60 * 60 * 24 * 30)
    hash_salt: str = Field(default="lifeline-dev-salt-change-me")
    google_oauth_client_id: str = Field(default="")

    # Database
    database_url: str = Field(default="sqlite+aiosqlite:///./lifeline.db")

    # Gemini LLM
    google_api_key: str = Field(default="")
    gemini_primary_model: str = Field(default="gemini-3.5-flash-lite")
    gemini_thinking_budget: int = Field(default=0)

    # Gradium EU Speech
    gradium_api_key: str = Field(default="")
    gradium_eu_asr_url: str = Field(default="wss://eu.api.gradium.ai/api/speech/asr")
    gradium_eu_tts_url: str = Field(default="wss://eu.api.gradium.ai/api/speech/tts")
    gradium_tts_model: str = Field(default="gradium-tts-beta-202611")
    audio_sample_rate: int = Field(default=16000)
    preview_audio_sample_rate: int = Field(default=48000)
    preview_script_timeout_seconds: float = Field(default=2.8)
    motivation_news_timeout_seconds: float = Field(default=3.0)
    motivation_news_cache_ttl_seconds: float = Field(default=180.0)
    motivation_llm_timeout_seconds: float = Field(default=4.5)

    # Vonage EU Voice & Verify v2
    vonage_api_key: str = Field(default="")
    vonage_api_secret: str = Field(default="")
    vonage_application_id: str = Field(default="")
    vonage_private_key_path: str = Field(default="")
    vonage_from_number: str = Field(default="+493012345678")
    vonage_webhook_secret: str = Field(default="")

    # Tavily Warm-Path Grounding
    tavily_api_key: str = Field(default="")

    # ClickHouse Telemetry
    clickhouse_host: str = Field(default="")
    clickhouse_port: int = Field(default=8123)
    clickhouse_user: str = Field(default="default")
    clickhouse_password: str = Field(default="")
    clickhouse_database: str = Field(default="lifeline_telemetry")
    clickhouse_use_https: bool = Field(default=False)
    clickhouse_fallback_dir: str = Field(default="./telemetry_fallback")

    # Voice pipeline tuning
    speculative_vad_threshold: float = Field(default=0.55)
    commit_vad_threshold: float = Field(default=0.80)
    abort_vad_threshold: float = Field(default=0.40)
    warm_grounding_timeout_seconds: float = Field(default=2.8)
    greeting_ttl_seconds: float = Field(default=120.0)

    @property
    def has_live_gemini(self) -> bool:
        return not self.use_fake_providers and bool(self.google_api_key.strip())

    @property
    def has_live_gradium(self) -> bool:
        return not self.use_fake_providers and bool(self.gradium_api_key.strip())

    @property
    def has_live_vonage(self) -> bool:
        return not self.use_fake_providers and bool(
            self.vonage_api_key.strip()
            and self.vonage_api_secret.strip()
            and self.vonage_application_id.strip()
        )

    @property
    def has_live_tavily(self) -> bool:
        return not self.use_fake_providers and bool(self.tavily_api_key.strip())

    @property
    def has_live_clickhouse(self) -> bool:
        return bool(self.clickhouse_host.strip())

    @property
    def ws_base_url(self) -> str:
        base = self.public_base_url.rstrip("/")
        if base.startswith("https://"):
            return "wss://" + base[len("https://") :]
        if base.startswith("http://"):
            return "ws://" + base[len("http://") :]
        return base


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()

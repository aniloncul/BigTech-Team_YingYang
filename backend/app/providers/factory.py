from __future__ import annotations

from dataclasses import dataclass

from app.core.config import Settings
from app.core.runtime_bus import InMemoryRuntimeBus
from app.domain.ports import (
    LLMStreamProvider,
    SearchGroundingProvider,
    SpeechProvider,
    TelemetrySink,
    TelephonyProvider,
)
from app.persistence.database import DatabaseManager
from app.providers.clickhouse.batch_writer import TelemetryBatcher
from app.providers.fakes.fake_providers import (
    FakeLLMStreamProvider,
    FakeSearchGroundingProvider,
    FakeSpeechProvider,
    FakeTelephonyProvider,
)
from app.providers.gradium.client import GradiumSpeechProvider
from app.providers.llm.gemini_provider import GeminiStreamProvider
from app.providers.tavily.client import TavilySearchClient
from app.providers.vonage.client import VonageEUClient


@dataclass(slots=True)
class AppContainer:
    """Dependency container holding live or fake provider adapters per capability."""

    settings: Settings
    db: DatabaseManager
    runtime_bus: InMemoryRuntimeBus
    speech_provider: SpeechProvider
    llm_provider: LLMStreamProvider
    telephony_provider: TelephonyProvider
    search_provider: SearchGroundingProvider
    telemetry: TelemetryBatcher


def build_container(settings: Settings) -> AppContainer:
    """Construct the application dependency container using Settings live/fake switches."""
    db = DatabaseManager(settings.database_url)
    runtime_bus = InMemoryRuntimeBus()

    speech_provider: SpeechProvider = (
        GradiumSpeechProvider(
            api_key=settings.gradium_api_key,
            asr_url=settings.gradium_eu_asr_url,
            tts_url=settings.gradium_eu_tts_url,
            commit_threshold=settings.commit_vad_threshold,
            tts_model=settings.gradium_tts_model,
        )
        if settings.has_live_gradium
        else FakeSpeechProvider()
    )

    llm_provider: LLMStreamProvider = (
        GeminiStreamProvider(api_key=settings.google_api_key)
        if settings.has_live_gemini
        else FakeLLMStreamProvider()
    )

    telephony_provider: TelephonyProvider = (
        VonageEUClient(
            api_key=settings.vonage_api_key,
            api_secret=settings.vonage_api_secret,
            application_id=settings.vonage_application_id,
            private_key_path=settings.vonage_private_key_path,
            from_number=settings.vonage_from_number,
        )
        if settings.has_live_vonage
        else FakeTelephonyProvider()
    )

    search_provider: SearchGroundingProvider = (
        TavilySearchClient(api_key=settings.tavily_api_key)
        if settings.has_live_tavily
        else FakeSearchGroundingProvider()
    )

    telemetry = TelemetryBatcher(
        host=settings.clickhouse_host,
        port=settings.clickhouse_port,
        user=settings.clickhouse_user,
        password=settings.clickhouse_password,
        database=settings.clickhouse_database,
        use_https=settings.clickhouse_use_https,
        fallback_dir=settings.clickhouse_fallback_dir,
    )

    return AppContainer(
        settings=settings,
        db=db,
        runtime_bus=runtime_bus,
        speech_provider=speech_provider,
        llm_provider=llm_provider,
        telephony_provider=telephony_provider,
        search_provider=search_provider,
        telemetry=telemetry,
    )

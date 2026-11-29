from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol, runtime_checkable

from app.domain.entities import VoiceLanguage


@dataclass(slots=True)
class STTEvent:
    """Event emitted by a streaming STT session."""

    kind: Literal["vad", "partial", "final", "error"]
    text: str = ""
    inactivity_prob: float = 0.0
    timestamp_ms: float = 0.0
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class WordTimestamp:
    """Word-level timing emitted by TTS for accurate barge-in transcript clipping."""

    word: str
    start_ms: float
    end_ms: float


@dataclass(slots=True)
class TTSAudioChunk:
    """PCM audio frame chunk emitted by a streaming TTS session."""

    pcm_bytes: bytes
    sample_rate: int = 16000
    word_timestamps: list[WordTimestamp] = field(default_factory=list)
    is_final: bool = False


@dataclass(slots=True)
class LLMUsageSnapshot:
    """Token and timing metadata reported by an LLM stream."""

    input_tokens: int = 0
    cached_tokens: int = 0
    output_tokens: int = 0
    thoughts_tokens: int = 0
    thinking_ms: float = 0.0


@dataclass(slots=True)
class LLMStreamChunk:
    """Token or tool-call delta yielded by an LLM streaming provider."""

    text_delta: str = ""
    tool_call_name: str | None = None
    tool_call_args: dict[str, Any] = field(default_factory=dict)
    is_final: bool = False
    usage: LLMUsageSnapshot | None = None


@dataclass(slots=True)
class OutboundCallResult:
    """Result returned after initiating an outbound telephony call."""

    vonage_uuid: str
    status: str


@dataclass(slots=True)
class VerificationStartResult:
    """Result returned by Verify v2 start."""

    request_id: str
    status: str = "pending"


@dataclass(slots=True)
class VerificationCheckResult:
    """Result returned by Verify v2 code verification."""

    verified: bool
    status: str


@dataclass(slots=True)
class SearchResult:
    """Web grounding snippet returned by Tavily."""

    title: str
    url: str
    content: str
    score: float = 0.0
    published_date: str = ""


@runtime_checkable
class STTStreamSession(Protocol):
    async def send_audio(self, pcm_chunk: bytes) -> None: ...
    async def close(self) -> None: ...
    def events(self) -> AsyncIterator[STTEvent]: ...


@runtime_checkable
class TTSStreamSession(Protocol):
    async def send_text(self, text: str) -> None: ...
    async def flush(self) -> None: ...
    async def end_stream(self) -> None: ...
    async def close(self) -> None: ...
    def audio_chunks(self) -> AsyncIterator[TTSAudioChunk]: ...


@runtime_checkable
class SpeechProvider(Protocol):
    async def open_stt_stream(
        self, language: VoiceLanguage, sample_rate: int = 16000
    ) -> STTStreamSession: ...

    async def open_tts_stream(
        self,
        language: VoiceLanguage,
        voice_id: str,
        sample_rate: int = 16000,
        json_config: dict[str, Any] | None = None,
        model_name: str | None = None,
    ) -> TTSStreamSession: ...

    async def synthesize_once(
        self,
        text: str,
        language: VoiceLanguage,
        voice_id: str,
        sample_rate: int = 16000,
        json_config: dict[str, Any] | None = None,
        model_name: str | None = None,
    ) -> bytes: ...


@runtime_checkable
class LLMStreamProvider(Protocol):
    def stream_reply(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
        model: str,
        thinking_budget: int = 0,
        enable_end_call_tool: bool = True,
    ) -> AsyncIterator[LLMStreamChunk]: ...

    async def generate_preview_script(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        model: str,
    ) -> str: ...

    async def generate_motivation_suggestion(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        model: str,
    ) -> str: ...


@runtime_checkable
class TelephonyProvider(Protocol):
    async def create_outbound_call(
        self,
        to_e164: str,
        ncco_ws_url: str,
        event_url: str,
        call_id: str,
    ) -> OutboundCallResult: ...

    async def hangup_call(self, vonage_uuid: str) -> None: ...

    async def start_phone_verification(
        self, to_e164: str, brand: str = "Lifeline"
    ) -> VerificationStartResult: ...

    async def check_phone_verification(
        self, request_id: str, code: str
    ) -> VerificationCheckResult: ...


@runtime_checkable
class SearchGroundingProvider(Protocol):
    async def search(
        self,
        query: str,
        max_results: int = 3,
        search_depth: str = "basic",
    ) -> list[SearchResult]: ...


@runtime_checkable
class TelemetrySink(Protocol):
    def emit(self, table: str, row: dict[str, Any]) -> None: ...
    async def flush(self) -> None: ...
    async def close(self) -> None: ...
    async def delete_user_telemetry(self, user_hash: str) -> None: ...
    async def query_recent_metrics(
        self, user_hash: str | None = None, limit: int = 200
    ) -> dict[str, list[dict[str, Any]]]: ...

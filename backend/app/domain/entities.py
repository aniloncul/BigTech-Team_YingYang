from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class VoiceLanguage(StrEnum):
    """Supported multilingual voice languages."""

    EN = "en"
    DE = "de"
    FR = "fr"
    PT = "pt"
    ES = "es"


class CallKind(StrEnum):
    """Supported call workflows."""

    ESCAPE = "escape"


class CallStatus(StrEnum):
    """Lifecycle states for an escape call."""

    SCHEDULED = "scheduled"
    GROUNDING = "grounding"
    DIALING = "dialing"
    RINGING = "ringing"
    ANSWERED = "answered"
    GREETING = "greeting"
    IN_CONVERSATION = "in_conversation"
    ENDING = "ending"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"


TERMINAL_CALL_STATUSES: frozenset[CallStatus] = frozenset(
    {
        CallStatus.COMPLETED,
        CallStatus.CANCELLED,
        CallStatus.FAILED,
    }
)


@dataclass(frozen=True, slots=True)
class Persona:
    """Caller persona preset with per-language Gradium voice IDs and voice personalization profile."""

    id: str
    slug: str
    display_name: str
    role_label: dict[str, str]
    descriptions: dict[str, str]
    voice_ids: dict[str, str]
    default_tone: str
    gender: str = "NEUTRAL"
    age: str = "30S"
    voice_style: str = "URGENT"


@dataclass(frozen=True, slots=True)
class EscapeScenario:
    """Escape call scenario preset with localized titles and fallback alibis."""

    id: str
    slug: str
    titles: dict[str, str]
    urgency_level: str
    default_alibi_prompts: dict[str, str]


@dataclass(slots=True)
class CallRecord:
    """Domain representation of a scheduled or active escape call."""

    id: str
    user_id: str
    user_hash: str
    phone_number_masked: str
    persona_id: str
    scenario_id: str
    language: VoiceLanguage
    kind: CallKind = CallKind.ESCAPE
    status: CallStatus = CallStatus.SCHEDULED
    city: str = "Berlin"
    custom_context: str = ""
    alibi_text: str = ""
    delay_seconds: int = 0
    vonage_call_uuid: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    started_at: datetime | None = None
    ended_at: datetime | None = None
    duration_ms: int = 0
    end_reason: str = ""


@dataclass(slots=True)
class StageSpan:
    """Fine-grained latency span within a call or turn."""

    call_id: str
    turn_id: str
    user_hash: str
    stage: str
    start_ms: float
    end_ms: float
    duration_ms: float
    provider: str = ""
    status: str = "ok"
    metadata_json: str = "{}"
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(slots=True)
class TurnMetric:
    """End-to-end metrics for a single conversational turn."""

    call_id: str
    turn_id: str
    turn_index: int
    user_hash: str
    language: str
    endpoint_ms: float = 0.0
    stt_ms: float = 0.0
    llm_ttft_ms: float = 0.0
    thinking_ms: float = 0.0
    tts_ttfb_ms: float = 0.0
    total_turn_ms: float = 0.0
    speculative_triggered: bool = False
    speculative_hit: bool = False
    speculative_aborted: bool = False
    speculative_saved_ms: float = 0.0
    barge_in_occurred: bool = False
    barge_in_clear_ack_ms: float = 0.0
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(slots=True)
class TranscriptTurn:
    """Consent-gated transcript record for a single utterance."""

    call_id: str
    turn_id: str
    turn_index: int
    user_hash: str
    speaker: str  # "user" | "assistant"
    language: str
    text: str
    clipped_by_barge_in: bool = False
    played_ms: float = 0.0
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(slots=True)
class LLMRequestMetric:
    """Per-LLM-stream telemetry record."""

    call_id: str
    turn_id: str
    user_hash: str
    model: str
    provider: str
    thinking_budget: int
    ttft_ms: float
    thinking_ms: float
    total_ms: float
    input_tokens: int = 0
    cached_tokens: int = 0
    output_tokens: int = 0
    thoughts_tokens: int = 0
    tool_called: str = ""
    status: str = "ok"
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(slots=True)
class TTSRequestMetric:
    """Per-TTS-stream telemetry record."""

    call_id: str
    turn_id: str
    user_hash: str
    provider: str
    voice_id: str
    language: str
    sample_rate: int
    ttfb_ms: float
    total_ms: float
    characters: int = 0
    audio_bytes: int = 0
    audio_ms: float = 0.0
    chunks_count: int = 0
    flushes_count: int = 0
    status: str = "ok"
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(slots=True)
class STTSessionMetric:
    """Session-level STT telemetry record."""

    call_id: str
    user_hash: str
    provider: str
    language: str
    sample_rate: int
    frames_sent: int = 0
    audio_ms: float = 0.0
    vad_events_count: int = 0
    partials_count: int = 0
    finals_count: int = 0
    avg_vad_step_ms: float = 0.0
    status: str = "ok"
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(slots=True)
class CallSummaryMetric:
    """Aggregate call summary emitted in CallSession.finally."""

    call_id: str
    user_hash: str
    persona_id: str
    scenario_id: str
    language: str
    status: str
    end_reason: str
    duration_ms: float
    turns_count: int
    greeting_ttfa_ms: float = 0.0
    speculative_hits: int = 0
    speculative_aborts: int = 0
    barge_ins: int = 0
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(slots=True)
class CallEventMetric:
    """Discrete call lifecycle event for observability."""

    call_id: str
    user_hash: str
    event_type: str
    payload_json: str = "{}"
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    @classmethod
    def from_dict(
        cls,
        call_id: str,
        user_hash: str,
        event_type: str,
        payload: dict[str, Any] | None = None,
    ) -> CallEventMetric:
        import json

        return cls(
            call_id=call_id,
            user_hash=user_hash,
            event_type=event_type,
            payload_json=json.dumps(payload or {}, separators=(",", ":")),
        )

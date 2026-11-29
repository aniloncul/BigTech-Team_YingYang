from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any

from pydantic import AfterValidator, AliasChoices, BaseModel, Field

from app.domain.entities import VoiceLanguage


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


UTCDateTime = Annotated[datetime, AfterValidator(_ensure_utc)]


class DevAuthRequest(BaseModel):
    email: str | None = Field(default="dev@lifeline.local", max_length=255)
    display_name: str | None = Field(
        default=None,
        max_length=120,
        validation_alias=AliasChoices("display_name", "name"),
    )


class GoogleAuthRequest(BaseModel):
    id_token: str = Field(..., min_length=10)


class RefreshAuthRequest(BaseModel):
    refresh_token: str = Field(..., min_length=10)


class UserProfileResponse(BaseModel):
    id: str
    email: str
    display_name: str
    user_hash: str
    verified_phone: str | None = None
    caller_from_number: str | None = None
    default_language: str = "en"
    transcript_storage_consent: bool = False
    created_at: UTCDateTime | None = None


class AuthTokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserProfileResponse


class PhoneVerifyStartRequest(BaseModel):
    phone_number: str = Field(
        ...,
        description="Strict German E.164 number (+49...)",
        validation_alias=AliasChoices("phone_number", "e164"),
    )


class PhoneVerifyStartResponse(BaseModel):
    request_id: str
    e164: str
    phone_masked: str
    status: str
    expires_in_seconds: int = 300


class PhoneVerifyCheckRequest(BaseModel):
    request_id: str = Field(..., min_length=4)
    code: str = Field(..., min_length=4, max_length=10)


class PhoneVerifyCheckResponse(BaseModel):
    verified: bool
    phone_masked: str | None = None
    status: str
    user: UserProfileResponse | None = None


class PersonaResponse(BaseModel):
    id: str
    slug: str
    display_name: str
    role_label: dict[str, str]
    descriptions: dict[str, str]
    voice_ids: dict[str, str]
    default_tone: str


class EscapeScenarioResponse(BaseModel):
    id: str
    slug: str
    titles: dict[str, str]
    urgency_level: str
    default_alibi_prompts: dict[str, str]


class EscapeCallCreateRequest(BaseModel):
    phone_number: str | None = Field(
        default=None, description="Verified +49 E.164 phone; defaults to user's latest verified number."
    )
    persona_id: str = Field(default="boss")
    scenario_id: str = Field(default="boring_meeting")
    language: VoiceLanguage = Field(default=VoiceLanguage.DE)
    city: str | None = Field(default="Berlin", max_length=120)
    custom_context: str | None = Field(
        default="",
        max_length=400,
        validation_alias=AliasChoices("custom_context", "context"),
    )
    delay_seconds: int = Field(default=0, ge=0, le=3600)


class DirectPhoneUpdateRequest(BaseModel):
    phone_number: str = Field(
        ...,
        description="Target E.164 phone number (+<country><digits>)",
        validation_alias=AliasChoices("phone_number", "e164", "target_phone"),
    )


class CallerPersonaCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    gender: str = Field(default="FEMALE", min_length=1, max_length=16)
    age: str = Field(default="20S", min_length=1, max_length=16)
    voice: str = Field(default="PANICKED", min_length=1, max_length=24)
    motivation: str = Field(..., min_length=1, max_length=600)


class CallerPersonaUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    gender: str | None = Field(default=None, min_length=1, max_length=16)
    age: str | None = Field(default=None, min_length=1, max_length=16)
    voice: str | None = Field(default=None, min_length=1, max_length=24)
    motivation: str | None = Field(default=None, min_length=1, max_length=600)


class CallerPersonaResponse(BaseModel):
    id: str
    name: str
    gender: str
    age: str
    voice: str
    motivation: str
    sort_order: int = 0
    created_at: UTCDateTime | None = None
    updated_at: UTCDateTime | None = None


class VoicePreviewRequest(BaseModel):
    voice: str = Field(default="PANICKED", max_length=24)
    gender: str = Field(default="FEMALE", max_length=16)
    age: str = Field(default="20S", max_length=16)
    language: VoiceLanguage = Field(default=VoiceLanguage.EN)
    caller_name: str | None = Field(default=None, max_length=120)
    motivation: str | None = Field(default=None, max_length=600)


class MotivationSuggestRequest(BaseModel):
    gender: str = Field(default="FEMALE", max_length=16)
    age: str = Field(default="20S", max_length=16)
    voice: str = Field(default="PANICKED", max_length=24)
    caller_name: str | None = Field(default=None, max_length=120)
    language: VoiceLanguage = Field(default=VoiceLanguage.EN)
    previous_motivations: list[str] = Field(default_factory=list, max_length=10)
    city: str | None = Field(default="Berlin", max_length=120)
    include_local_news: bool = Field(default=True)


class MotivationSuggestResponse(BaseModel):
    motivation: str
    source: str = "gemini"
    used_local_news: bool = False
    news_headline: str | None = None
    news_url: str | None = None
    city: str | None = None


class BackroomsCallCreateRequest(BaseModel):
    caller_id: str | None = Field(default=None, max_length=64)
    caller_name: str = Field(..., min_length=1, max_length=120)
    gender: str = Field(default="FEMALE", max_length=16)
    age: str = Field(default="20S", max_length=16)
    voice: str = Field(default="PANICKED", max_length=24)
    motivation: str = Field(..., min_length=1, max_length=600)
    delay_seconds: int = Field(default=10, ge=0, le=3600)
    target_phone: str | None = Field(
        default=None,
        validation_alias=AliasChoices("target_phone", "phone_number", "e164"),
    )
    language: VoiceLanguage = Field(default=VoiceLanguage.EN)
    city: str | None = Field(default="Berlin", max_length=120)


class CallResponse(BaseModel):
    id: str
    status: str
    kind: str
    persona_id: str
    scenario_id: str
    language: str
    phone_masked: str
    city: str
    alibi_text: str
    delay_seconds: int
    caller_name: str | None = None
    caller_gender: str | None = None
    caller_age: str | None = None
    caller_voice: str | None = None
    caller_motivation: str | None = None
    caller_from_number: str | None = None
    vonage_call_uuid: str | None = None
    end_reason: str = ""
    duration_ms: int = 0
    created_at: UTCDateTime
    started_at: UTCDateTime | None = None
    ended_at: UTCDateTime | None = None


class TranscriptTurnResponse(BaseModel):
    turn_index: int
    speaker: str
    language: str
    text: str
    clipped_by_barge_in: bool
    played_ms: float
    created_at: UTCDateTime


class CallTranscriptResponse(BaseModel):
    call_id: str
    turns: list[TranscriptTurnResponse]


class ConsentsResponse(BaseModel):
    telemetry_metrics: bool
    transcript_storage: bool
    web_grounding: bool
    updated_at: UTCDateTime
    type: str = "transcript_storage"
    granted: bool = False


class ConsentsUpdateRequest(BaseModel):
    telemetry_metrics: bool | None = None
    transcript_storage: bool | None = None
    web_grounding: bool | None = None
    type: str | None = None
    granted: bool | None = None


class DeleteMeResponse(BaseModel):
    deleted: bool
    user_hash: str


class LatencyInsightsResponse(BaseModel):
    sample_turns: int
    sample_calls: int
    dominant_bottleneck: str
    speculative_hit_rate: float
    avg_speculative_saved_ms: float
    barge_in_clear_ack_p95_ms: float
    total_turn_p50_ms: float
    total_turn_p95_ms: float
    stages: list[dict[str, Any]]
    recommendations: list[str]

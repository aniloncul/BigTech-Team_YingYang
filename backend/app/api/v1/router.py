from __future__ import annotations

import asyncio
import contextlib
import io
import json
import logging
import urllib.parse
import uuid
import wave
from collections.abc import AsyncIterator
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any

from fastapi import (
    APIRouter,
    Depends,
    Header,
    HTTPException,
    Request,
    Response,
    WebSocket,
    status,
)
from fastapi.responses import StreamingResponse
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.escape_context_agent import EscapeContextAgent
from app.agents.latency_diagnostician_agent import LatencyDiagnosticianAgent
from app.agents.motivation_news_agent import MotivationNewsAgent
from app.api.v1.deps import get_container, get_current_user, get_db_session
from app.api.v1.schemas import (
    AuthTokenResponse,
    BackroomsCallCreateRequest,
    CallerPersonaCreateRequest,
    CallerPersonaResponse,
    CallerPersonaUpdateRequest,
    CallResponse,
    CallTranscriptResponse,
    ConsentsResponse,
    ConsentsUpdateRequest,
    DeleteMeResponse,
    DevAuthRequest,
    DirectPhoneUpdateRequest,
    EscapeCallCreateRequest,
    EscapeScenarioResponse,
    GoogleAuthRequest,
    LatencyInsightsResponse,
    MotivationSuggestRequest,
    MotivationSuggestResponse,
    PersonaResponse,
    PhoneVerifyCheckRequest,
    PhoneVerifyCheckResponse,
    PhoneVerifyStartRequest,
    PhoneVerifyStartResponse,
    RefreshAuthRequest,
    TranscriptTurnResponse,
    UserProfileResponse,
    VoicePreviewRequest,
)
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_user_id,
    mask_phone_number,
    validate_e164,
    validate_german_e164,
    verify_google_id_token,
    verify_vonage_webhook_jwt,
)
from app.domain.entities import TERMINAL_CALL_STATUSES, CallStatus, VoiceLanguage
from app.persistence.database import (
    ESCAPE_SCENARIOS_CATALOG,
    PERSONAS_CATALOG,
    CallModel,
    ConsentModel,
    CustomCallerModel,
    PhoneNumberModel,
    TranscriptTurnModel,
    UserModel,
    ensure_user_callers,
    ensure_user_consents,
    get_persona,
    get_scenario,
    resolve_call_persona,
)
from app.providers.factory import AppContainer
from app.providers.vonage.client import VonageAPIError
from app.voice.audio_dynamics import process_utterance_pcm, resolve_audio_dynamics
from app.voice.gateway import handle_voice_websocket
from app.voice.voice_profile import (
    apply_gradium_prosody,
    build_preview_script_prompt,
    fallback_preview_script,
    resolve_gradium_voice_settings,
    sanitize_spoken_script,
)

router = APIRouter()
logger = logging.getLogger("uvicorn.error")

# Keep references to background call-orchestration tasks so GC never cancels them prematurely.
_BACKGROUND_CALL_TASKS: dict[str, asyncio.Task[None]] = {}

_PERSONA_ID_ALIASES: dict[str, str] = {
    "persona_marcus": "boss",
    "persona_clara": "mom",
    "persona_lukas": "courier",
}

_SCENARIO_ID_ALIASES: dict[str, str] = {
    "unwanted_conversation": "unwanted_chat",
}


def _resolve_caller_from_number(container: AppContainer) -> str | None:
    raw = (container.settings.vonage_from_number or "").strip()
    if not raw:
        return None
    try:
        return validate_e164(raw)
    except ValueError:
        return raw


async def _build_user_profile(
    db: AsyncSession,
    user: UserModel,
    caller_from_number: str | None = None,
) -> UserProfileResponse:
    phone_res = await db.execute(
        select(PhoneNumberModel)
        .where(
            PhoneNumberModel.user_id == user.id,
            PhoneNumberModel.verified.is_(True),
        )
        .order_by(PhoneNumberModel.verified_at.desc())
    )
    verified_phone_row = phone_res.scalars().first()
    consent = await ensure_user_consents(db, user.id)
    return UserProfileResponse(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        user_hash=user.user_hash,
        verified_phone=verified_phone_row.e164 if verified_phone_row else None,
        caller_from_number=caller_from_number,
        default_language="en",
        transcript_storage_consent=bool(consent.transcript_storage),
        created_at=user.created_at,
    )


def _issue_auth_response(
    user: UserModel,
    user_profile: UserProfileResponse,
    container: AppContainer,
) -> AuthTokenResponse:
    settings = container.settings
    access = create_access_token(
        user.id,
        settings.jwt_secret,
        ttl_seconds=settings.jwt_access_ttl_seconds,
        extra_claims={"user_hash": user.user_hash},
    )
    refresh = create_refresh_token(
        user.id,
        settings.jwt_secret,
        ttl_seconds=settings.jwt_refresh_ttl_seconds,
    )
    return AuthTokenResponse(
        access_token=access,
        refresh_token=refresh,
        expires_in=settings.jwt_access_ttl_seconds,
        user=user_profile,
    )


def _call_to_response(
    call: CallModel,
    caller_from_number: str | None = None,
) -> CallResponse:
    return CallResponse(
        id=call.id,
        status=call.status,
        kind=call.kind,
        persona_id=call.persona_id,
        scenario_id=call.scenario_id,
        language=call.language,
        phone_masked=call.phone_masked,
        city=call.city,
        alibi_text=call.alibi_text,
        delay_seconds=call.delay_seconds,
        caller_name=call.caller_name,
        caller_gender=call.caller_gender,
        caller_age=call.caller_age,
        caller_voice=call.caller_voice,
        caller_motivation=call.caller_motivation,
        caller_from_number=caller_from_number,
        vonage_call_uuid=call.vonage_call_uuid,
        end_reason=call.end_reason,
        duration_ms=call.duration_ms,
        created_at=call.created_at,
        started_at=call.started_at,
        ended_at=call.ended_at,
    )


def _caller_to_response(caller: CustomCallerModel) -> CallerPersonaResponse:
    return CallerPersonaResponse(
        id=caller.id,
        name=caller.name,
        gender=caller.gender,
        age=caller.age,
        voice=caller.voice,
        motivation=caller.motivation,
        sort_order=caller.sort_order,
        created_at=caller.created_at,
        updated_at=caller.updated_at,
    )


def _pcm_to_wav(pcm_bytes: bytes, sample_rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return buf.getvalue()


@router.get("/healthz", tags=["health"])
async def healthz(container: AppContainer = Depends(get_container)) -> dict[str, Any]:
    s = container.settings
    return {
        "status": "ok",
        "env": s.app_env,
        "mode": "fake" if s.use_fake_providers else "live",
        "providers": {
            "gemini": "live" if s.has_live_gemini else "fake",
            "gradium": "live" if s.has_live_gradium else "fake",
            "vonage": "live" if s.has_live_vonage else "fake",
            "tavily": "live" if s.has_live_tavily else "fake",
            "clickhouse": "live" if s.has_live_clickhouse else "jsonl_fallback",
        },
    }


@router.post("/v1/auth/google", response_model=AuthTokenResponse, tags=["auth"])
async def auth_google(
    body: GoogleAuthRequest,
    container: AppContainer = Depends(get_container),
    db: AsyncSession = Depends(get_db_session),
) -> AuthTokenResponse:
    try:
        claims = await verify_google_id_token(
            body.id_token, expected_client_id=container.settings.google_oauth_client_id
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    ext_sub = f"google:{claims['sub']}"
    email = str(claims.get("email", f"{claims['sub']}@google.local"))
    display_name = str(claims.get("name", email.split("@", 1)[0]))

    res = await db.execute(select(UserModel).where(UserModel.external_subject == ext_sub))
    user = res.scalar_one_or_none()
    if user is None:
        uid = str(uuid.uuid4())
        user = UserModel(
            id=uid,
            auth_provider="google",
            external_subject=ext_sub,
            email=email,
            display_name=display_name,
            user_hash=hash_user_id(uid, container.settings.hash_salt),
        )
        db.add(user)
        await db.flush()
    await ensure_user_consents(db, user.id)
    profile = await _build_user_profile(
        db, user, caller_from_number=_resolve_caller_from_number(container)
    )
    await db.commit()
    return _issue_auth_response(user, profile, container)


@router.post("/v1/auth/dev", response_model=AuthTokenResponse, tags=["auth"])
async def auth_dev(
    body: DevAuthRequest | None = None,
    container: AppContainer = Depends(get_container),
    db: AsyncSession = Depends(get_db_session),
) -> AuthTokenResponse:
    if not container.settings.dev_auth_enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Developer authentication is disabled",
        )
    payload = body or DevAuthRequest()
    normalized_email = (payload.email or "dev@lifeline.local").strip().lower() or "dev@lifeline.local"
    display_name = (payload.display_name or "Lifeline Dev").strip() or "Lifeline Dev"
    ext_sub = f"dev:{normalized_email}"
    res = await db.execute(select(UserModel).where(UserModel.external_subject == ext_sub))
    user = res.scalar_one_or_none()
    if user is None:
        uid = str(uuid.uuid4())
        user = UserModel(
            id=uid,
            auth_provider="dev",
            external_subject=ext_sub,
            email=normalized_email,
            display_name=display_name,
            user_hash=hash_user_id(uid, container.settings.hash_salt),
        )
        db.add(user)
        await db.flush()
    await ensure_user_consents(db, user.id)
    profile = await _build_user_profile(
        db, user, caller_from_number=_resolve_caller_from_number(container)
    )
    await db.commit()
    return _issue_auth_response(user, profile, container)


@router.post("/v1/auth/refresh", response_model=AuthTokenResponse, tags=["auth"])
async def auth_refresh(
    body: RefreshAuthRequest,
    container: AppContainer = Depends(get_container),
    db: AsyncSession = Depends(get_db_session),
) -> AuthTokenResponse:
    try:
        claims = decode_token(
            body.refresh_token,
            container.settings.jwt_secret,
            expected_type="refresh",
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    user = await db.get(UserModel, str(claims["sub"]))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found",
        )
    profile = await _build_user_profile(
        db, user, caller_from_number=_resolve_caller_from_number(container)
    )
    await db.commit()
    return _issue_auth_response(user, profile, container)


@router.get("/v1/me", response_model=UserProfileResponse, tags=["auth"])
async def get_me(
    current_user: UserModel = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
    db: AsyncSession = Depends(get_db_session),
) -> UserProfileResponse:
    profile = await _build_user_profile(
        db, current_user, caller_from_number=_resolve_caller_from_number(container)
    )
    await db.commit()
    return profile


@router.put("/v1/me/phone", response_model=UserProfileResponse, tags=["phone"])
async def update_target_phone(
    body: DirectPhoneUpdateRequest,
    current_user: UserModel = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
    db: AsyncSession = Depends(get_db_session),
) -> UserProfileResponse:
    """Register or update target E.164 line directly for Backrooms Screen 01 & 06."""
    try:
        e164 = validate_e164(body.phone_number)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc

    masked = mask_phone_number(e164)
    now = datetime.now(UTC)
    phone_row = PhoneNumberModel(
        user_id=current_user.id,
        e164=e164,
        masked=masked,
        verified=True,
        verified_at=now,
    )
    db.add(phone_row)
    await db.flush()
    profile = await _build_user_profile(
        db, current_user, caller_from_number=_resolve_caller_from_number(container)
    )
    await db.commit()
    return profile


@router.post("/v1/phone/verify/start", response_model=PhoneVerifyStartResponse, tags=["phone"])
async def phone_verify_start(
    body: PhoneVerifyStartRequest,
    current_user: UserModel = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
    db: AsyncSession = Depends(get_db_session),
) -> PhoneVerifyStartResponse:
    try:
        e164 = validate_german_e164(body.phone_number)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc

    if not container.runtime_bus.check_rate_limit(
        f"verify:{current_user.id}", max_requests=5, window_seconds=300
    ):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many verification attempts. Please wait a few minutes.",
        )

    try:
        result = await container.telephony_provider.start_phone_verification(e164)
    except VonageAPIError as exc:
        http_status = exc.status_code if 400 <= exc.status_code < 500 else status.HTTP_502_BAD_GATEWAY
        raise HTTPException(status_code=http_status, detail=exc.detail) from exc

    masked = mask_phone_number(e164)

    phone_row = PhoneNumberModel(
        user_id=current_user.id,
        e164=e164,
        masked=masked,
        verified=False,
        verify_request_id=result.request_id,
    )
    db.add(phone_row)
    await db.commit()

    return PhoneVerifyStartResponse(
        request_id=result.request_id,
        e164=e164,
        phone_masked=masked,
        status=result.status,
        expires_in_seconds=300,
    )


@router.post("/v1/phone/verify/check", response_model=PhoneVerifyCheckResponse, tags=["phone"])
async def phone_verify_check(
    body: PhoneVerifyCheckRequest,
    current_user: UserModel = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
    db: AsyncSession = Depends(get_db_session),
) -> PhoneVerifyCheckResponse:
    res = await db.execute(
        select(PhoneNumberModel).where(
            PhoneNumberModel.user_id == current_user.id,
            PhoneNumberModel.verify_request_id == body.request_id,
        )
    )
    phone_row = res.scalar_one_or_none()
    if phone_row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Verification request not found",
        )

    try:
        check = await container.telephony_provider.check_phone_verification(
            body.request_id, body.code
        )
    except VonageAPIError as exc:
        http_status = exc.status_code if 400 <= exc.status_code < 500 else status.HTTP_502_BAD_GATEWAY
        raise HTTPException(status_code=http_status, detail=exc.detail) from exc

    if check.verified:
        phone_row.verified = True
        phone_row.verified_at = datetime.now(UTC)
        await db.commit()

    profile = await _build_user_profile(
        db, current_user, caller_from_number=_resolve_caller_from_number(container)
    )
    return PhoneVerifyCheckResponse(
        verified=check.verified,
        phone_masked=phone_row.masked,
        status=check.status,
        user=profile,
    )


@router.get("/v1/personas", response_model=list[PersonaResponse], tags=["catalog"])
async def list_personas() -> list[PersonaResponse]:
    return [PersonaResponse(**asdict(p)) for p in PERSONAS_CATALOG]


@router.get("/v1/scenarios", response_model=list[EscapeScenarioResponse], tags=["catalog"])
async def list_scenarios() -> list[EscapeScenarioResponse]:
    return [EscapeScenarioResponse(**asdict(s)) for s in ESCAPE_SCENARIOS_CATALOG]


@router.get("/v1/callers", response_model=list[CallerPersonaResponse], tags=["callers"])
async def list_callers(
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[CallerPersonaResponse]:
    callers = await ensure_user_callers(db, current_user)
    await db.commit()
    return [_caller_to_response(c) for c in callers]


@router.post(
    "/v1/callers",
    response_model=CallerPersonaResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["callers"],
)
async def create_caller(
    body: CallerPersonaCreateRequest,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> CallerPersonaResponse:
    await ensure_user_callers(db, current_user)
    max_order_res = await db.execute(
        select(func.coalesce(func.max(CustomCallerModel.sort_order), -1)).where(
            CustomCallerModel.user_id == current_user.id
        )
    )
    next_order = int(max_order_res.scalar_one()) + 1
    caller = CustomCallerModel(
        user_id=current_user.id,
        name=body.name.strip(),
        gender=body.gender.strip().upper(),
        age=body.age.strip().upper(),
        voice=body.voice.strip().upper(),
        motivation=body.motivation.strip(),
        sort_order=next_order,
    )
    db.add(caller)
    await db.commit()
    await db.refresh(caller)
    return _caller_to_response(caller)


@router.put("/v1/callers/{caller_id}", response_model=CallerPersonaResponse, tags=["callers"])
async def update_caller(
    caller_id: str,
    body: CallerPersonaUpdateRequest,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> CallerPersonaResponse:
    caller = await db.get(CustomCallerModel, caller_id)
    if caller is None or caller.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Caller not found")

    if body.name is not None:
        caller.name = body.name.strip()
    if body.gender is not None:
        caller.gender = body.gender.strip().upper()
    if body.age is not None:
        caller.age = body.age.strip().upper()
    if body.voice is not None:
        caller.voice = body.voice.strip().upper()
    if body.motivation is not None:
        caller.motivation = body.motivation.strip()
    caller.updated_at = datetime.now(UTC)

    await db.commit()
    await db.refresh(caller)
    return _caller_to_response(caller)


@router.delete("/v1/callers/{caller_id}", tags=["callers"])
async def delete_caller(
    caller_id: str,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    caller = await db.get(CustomCallerModel, caller_id)
    if caller is None or caller.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Caller not found")
    await db.delete(caller)
    await db.commit()
    return {"deleted": True, "id": caller_id}


@router.post(
    "/v1/callers/suggest-motivation",
    response_model=MotivationSuggestResponse,
    tags=["callers"],
)
async def suggest_caller_motivation(
    body: MotivationSuggestRequest,
    current_user: UserModel = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
    db: AsyncSession = Depends(get_db_session),
) -> MotivationSuggestResponse:
    """Scan local major news via Tavily and ask Gemini for an emotion-compatible motivation."""
    consent = await ensure_user_consents(db, current_user.id)
    cache_ttl = (
        container.settings.motivation_news_cache_ttl_seconds
        if container.settings.has_live_tavily
        else 0.0
    )
    agent = MotivationNewsAgent(
        search_provider=container.search_provider,
        llm_provider=container.llm_provider,
        telemetry=container.telemetry,
        gemini_model=container.settings.gemini_primary_model,
        news_timeout_seconds=container.settings.motivation_news_timeout_seconds,
        llm_timeout_seconds=container.settings.motivation_llm_timeout_seconds,
        news_cache_ttl_seconds=cache_ttl,
    )
    outcome = await agent.suggest(
        gender=body.gender,
        age=body.age,
        voice=body.voice,
        language=body.language,
        caller_name=body.caller_name,
        previous_motivations=body.previous_motivations,
        city=body.city,
        include_local_news=body.include_local_news,
        web_grounding_enabled=bool(consent.web_grounding),
        user_hash=current_user.user_hash,
        telemetry_enabled=bool(consent.telemetry_metrics),
    )
    return MotivationSuggestResponse(
        motivation=outcome.motivation,
        source=outcome.source,
        used_local_news=outcome.used_local_news,
        news_headline=outcome.news_headline,
        news_url=outcome.news_url,
        city=outcome.city,
    )


@router.post("/v1/voices/preview", tags=["callers"])
async def preview_voice(
    body: VoicePreviewRequest,
    current_user: UserModel = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> Response:
    """Generate a persona-tailored preview script via Gemini and synthesize HD WAV via Gradium."""
    _ = current_user
    voice_key = body.voice.strip().upper()
    voice_settings = resolve_gradium_voice_settings(
        gender=body.gender,
        age=body.age,
        voice=voice_key,
        language=body.language,
        expressive_model=container.settings.gradium_tts_model,
    )
    preview_sample_rate = container.settings.preview_audio_sample_rate
    json_config = voice_settings.to_json_config(sample_rate=preview_sample_rate)
    dynamics = resolve_audio_dynamics(voice=voice_key, age=body.age)

    system_prompt, user_prompt = build_preview_script_prompt(
        gender=body.gender,
        age=body.age,
        voice=voice_key,
        language=body.language,
        caller_name=body.caller_name,
        motivation=body.motivation,
    )
    preview_source = "gemini"
    sample_text = ""
    try:
        raw_script = await asyncio.wait_for(
            container.llm_provider.generate_preview_script(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                model=container.settings.gemini_primary_model,
            ),
            timeout=container.settings.preview_script_timeout_seconds,
        )
        sample_text = sanitize_spoken_script(raw_script)
    except Exception as exc:
        logger.warning("Gemini preview script generation fell back to catalog script: %s", exc)

    if not sample_text:
        preview_source = "fallback"
        sample_text = fallback_preview_script(
            gender=body.gender,
            age=body.age,
            voice=voice_key,
            language=body.language,
            caller_name=body.caller_name,
            motivation=body.motivation,
        )

    tts_text = apply_gradium_prosody(
        sample_text,
        voice=voice_key,
        age=body.age,
        language=body.language,
    )
    pcm = await container.speech_provider.synthesize_once(
        text=tts_text,
        language=body.language,
        voice_id=voice_settings.voice_id,
        sample_rate=preview_sample_rate,
        json_config=json_config,
        model_name=voice_settings.model_name,
    )
    pcm = process_utterance_pcm(
        pcm,
        sample_rate=preview_sample_rate,
        voice=voice_key,
        age=body.age,
    )
    wav_bytes = _pcm_to_wav(pcm, sample_rate=preview_sample_rate)
    headers = {
        "X-Voice-Id": voice_settings.voice_id,
        "X-Voice-Model": voice_settings.model_name,
        "X-Voice-Padding-Bonus": str(json_config["padding_bonus"]),
        "X-Voice-Temp": str(json_config["temp"]),
        "X-Voice-Tempo": str(round(dynamics.tempo, 2)),
        "X-Voice-Target-Dbfs": str(dynamics.target_dbfs),
        "X-Preview-Source": preview_source,
        "X-Preview-Script": urllib.parse.quote(sample_text, safe=" ,.!?-"),
    }
    return Response(content=wav_bytes, media_type="audio/wav", headers=headers)


async def _run_scheduled_call(call_id: str, container: AppContainer) -> None:
    """Execute warm-path grounding during delay window, then dial via Vonage EU."""
    try:
        async with container.db.session_factory() as db:
            call = await db.get(CallModel, call_id)
            if call is None or call.status == CallStatus.CANCELLED.value:
                return
            consent = await ensure_user_consents(db, call.user_id)
            web_grounding_enabled = bool(consent.web_grounding)
            telemetry_enabled = bool(consent.telemetry_metrics)
            persona = resolve_call_persona(call)
            scenario = get_scenario(call.scenario_id)
            language = VoiceLanguage(call.language)
            delay_seconds = call.delay_seconds
            city = call.city
            custom_context = (
                f"[BACKROOMS] {call.caller_motivation}"
                if call.caller_motivation
                else call.custom_context
            )
            user_hash = call.user_hash
            phone_e164 = call.phone_e164

            call.status = CallStatus.GROUNDING.value
            await db.commit()

        container.runtime_bus.publish_event(
            call_id,
            "call.status",
            {"call_id": call_id, "status": CallStatus.GROUNDING.value},
        )

        agent = EscapeContextAgent(
            search_provider=container.search_provider,
            speech_provider=container.speech_provider,
            runtime_bus=container.runtime_bus,
            telemetry=container.telemetry,
            llm_provider=container.llm_provider,
            gemini_model=container.settings.gemini_primary_model,
            grounding_timeout_seconds=container.settings.warm_grounding_timeout_seconds,
            sample_rate=container.settings.audio_sample_rate,
            greeting_ttl_seconds=container.settings.greeting_ttl_seconds,
        )

        async def _delay_if_needed() -> None:
            if delay_seconds > 0:
                await asyncio.sleep(delay_seconds)

        grounded, _ = await asyncio.gather(
            agent.prepare_call_context(
                call_id=call_id,
                user_hash=user_hash,
                persona=persona,
                scenario=scenario,
                language=language,
                city=city,
                custom_context=custom_context,
                web_grounding_enabled=web_grounding_enabled,
                telemetry_enabled=telemetry_enabled,
            ),
            _delay_if_needed(),
        )

        should_dial = False
        async with container.runtime_bus.get_call_lock(call_id):
            async with container.db.session_factory() as db:
                call = await db.get(CallModel, call_id)
                if call is None or call.status in (
                    CallStatus.CANCELLED.value,
                    CallStatus.COMPLETED.value,
                    CallStatus.FAILED.value,
                    CallStatus.ANSWERED.value,
                    CallStatus.GREETING.value,
                    CallStatus.IN_CONVERSATION.value,
                ):
                    return
                call.alibi_text = grounded.alibi_text
                if call.status in (CallStatus.SCHEDULED.value, CallStatus.GROUNDING.value):
                    call.status = CallStatus.DIALING.value
                should_dial = True
                await db.commit()

        if not should_dial:
            return

        container.runtime_bus.publish_event(
            call_id,
            "call.status",
            {"call_id": call_id, "status": CallStatus.DIALING.value},
        )

        ws_url = f"{container.settings.ws_base_url}/v1/voice/ws/{call_id}"
        event_url = f"{container.settings.public_base_url.rstrip('/')}/webhooks/vonage/event"
        outbound = await container.telephony_provider.create_outbound_call(
            to_e164=phone_e164,
            ncco_ws_url=ws_url,
            event_url=event_url,
            call_id=call_id,
        )

        ringing_emitted = False
        async with container.runtime_bus.get_call_lock(call_id):
            async with container.db.session_factory() as db:
                call = await db.get(CallModel, call_id)
                if call is not None and call.status != CallStatus.CANCELLED.value:
                    call.vonage_call_uuid = outbound.vonage_uuid
                    if call.status == CallStatus.DIALING.value:
                        call.status = CallStatus.RINGING.value
                        ringing_emitted = True
                    await db.commit()

        if ringing_emitted:
            container.runtime_bus.publish_event(
                call_id,
                "call.status",
                {
                    "call_id": call_id,
                    "status": CallStatus.RINGING.value,
                    "vonage_call_uuid": outbound.vonage_uuid,
                },
            )
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        async with container.db.session_factory() as db:
            call = await db.get(CallModel, call_id)
            if call is not None and call.status not in {s.value for s in TERMINAL_CALL_STATUSES}:
                call.status = CallStatus.FAILED.value
                call.end_reason = f"dial_error:{type(exc).__name__}"
                call.ended_at = datetime.now(UTC)
                await db.commit()
        container.runtime_bus.publish_event(
            call_id,
            "call.failed",
            {"call_id": call_id, "error": str(exc)},
        )
    finally:
        _BACKGROUND_CALL_TASKS.pop(call_id, None)


@router.get("/v1/calls", response_model=list[CallResponse], tags=["calls"])
async def list_calls(
    current_user: UserModel = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
    db: AsyncSession = Depends(get_db_session),
) -> list[CallResponse]:
    res = await db.execute(
        select(CallModel)
        .where(CallModel.user_id == current_user.id)
        .order_by(CallModel.created_at.desc())
        .limit(50)
    )
    caller_from_number = _resolve_caller_from_number(container)
    return [_call_to_response(c, caller_from_number=caller_from_number) for c in res.scalars().all()]


@router.post(
    "/v1/calls/escape",
    response_model=CallResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["calls"],
)
async def create_escape_call(
    body: EscapeCallCreateRequest,
    current_user: UserModel = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
    db: AsyncSession = Depends(get_db_session),
) -> CallResponse:
    resolved_persona_id = _PERSONA_ID_ALIASES.get(body.persona_id, body.persona_id)
    resolved_scenario_id = _SCENARIO_ID_ALIASES.get(body.scenario_id, body.scenario_id)
    try:
        persona = get_persona(resolved_persona_id)
        scenario = get_scenario(resolved_scenario_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc

    if not container.runtime_bus.check_rate_limit(
        f"calls:{current_user.id}", max_requests=10, window_seconds=300
    ):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Call rate limit exceeded",
        )

    if body.phone_number:
        try:
            e164 = validate_german_e164(body.phone_number)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
            ) from exc
        phone_res = await db.execute(
            select(PhoneNumberModel).where(
                PhoneNumberModel.user_id == current_user.id,
                PhoneNumberModel.e164 == e164,
                PhoneNumberModel.verified.is_(True),
            )
        )
        phone_row = phone_res.scalar_one_or_none()
    else:
        phone_res = await db.execute(
            select(PhoneNumberModel)
            .where(
                PhoneNumberModel.user_id == current_user.id,
                PhoneNumberModel.verified.is_(True),
            )
            .order_by(PhoneNumberModel.verified_at.desc())
        )
        phone_row = phone_res.scalars().first()

    if phone_row is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A verified +49 German phone number is required before placing an escape call",
        )

    call_id = str(uuid.uuid4())
    default_alibi = scenario.default_alibi_prompts.get(
        body.language.value, scenario.default_alibi_prompts["en"]
    )
    call = CallModel(
        id=call_id,
        user_id=current_user.id,
        user_hash=current_user.user_hash,
        phone_e164=phone_row.e164,
        phone_masked=phone_row.masked,
        persona_id=persona.id,
        scenario_id=scenario.id,
        language=body.language.value,
        kind="escape",
        status=CallStatus.SCHEDULED.value,
        city=(body.city or "Berlin").strip() or "Berlin",
        custom_context=(body.custom_context or "").strip(),
        alibi_text=default_alibi,
        delay_seconds=body.delay_seconds,
    )
    db.add(call)
    await db.commit()
    await db.refresh(call)

    container.runtime_bus.publish_event(
        call.id,
        "call.scheduled",
        {"call_id": call.id, "status": call.status, "delay_seconds": call.delay_seconds},
    )

    task = asyncio.create_task(_run_scheduled_call(call.id, container))
    _BACKGROUND_CALL_TASKS[call.id] = task
    return _call_to_response(call, caller_from_number=_resolve_caller_from_number(container))


@router.post(
    "/v1/calls/backrooms",
    response_model=CallResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["calls"],
)
async def create_backrooms_call(
    body: BackroomsCallCreateRequest,
    current_user: UserModel = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
    db: AsyncSession = Depends(get_db_session),
) -> CallResponse:
    """Schedule a Backrooms exit call with custom caller persona, voice urgency, and delay."""
    if not container.runtime_bus.check_rate_limit(
        f"calls:{current_user.id}", max_requests=20, window_seconds=300
    ):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Call rate limit exceeded",
        )

    phone_e164: str | None = None
    phone_masked: str | None = None
    if body.target_phone:
        try:
            phone_e164 = validate_e164(body.target_phone)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
            ) from exc
        phone_masked = mask_phone_number(phone_e164)
    else:
        phone_res = await db.execute(
            select(PhoneNumberModel)
            .where(
                PhoneNumberModel.user_id == current_user.id,
                PhoneNumberModel.verified.is_(True),
            )
            .order_by(PhoneNumberModel.verified_at.desc())
        )
        phone_row = phone_res.scalars().first()
        if phone_row is not None:
            phone_e164 = phone_row.e164
            phone_masked = phone_row.masked

    if not phone_e164 or not phone_masked:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A target phone number is required before triggering an exit call",
        )

    call_id = str(uuid.uuid4())
    clean_name = body.caller_name.strip()
    clean_gender = body.gender.strip().upper()
    clean_age = body.age.strip().upper()
    clean_voice = body.voice.strip().upper()
    clean_motivation = body.motivation.strip()

    call = CallModel(
        id=call_id,
        user_id=current_user.id,
        user_hash=current_user.user_hash,
        phone_e164=phone_e164,
        phone_masked=phone_masked,
        persona_id=body.caller_id or f"custom:{call_id[:8]}",
        scenario_id="bad_date",
        language=body.language.value,
        kind="escape",
        status=CallStatus.SCHEDULED.value,
        city=(body.city or "Berlin").strip() or "Berlin",
        custom_context=clean_motivation,
        alibi_text=clean_motivation,
        delay_seconds=body.delay_seconds,
        caller_name=clean_name,
        caller_gender=clean_gender,
        caller_age=clean_age,
        caller_voice=clean_voice,
        caller_motivation=clean_motivation,
    )
    db.add(call)
    await db.commit()
    await db.refresh(call)

    container.runtime_bus.publish_event(
        call.id,
        "call.scheduled",
        {"call_id": call.id, "status": call.status, "delay_seconds": call.delay_seconds},
    )

    task = asyncio.create_task(_run_scheduled_call(call.id, container))
    _BACKGROUND_CALL_TASKS[call.id] = task
    return _call_to_response(call, caller_from_number=_resolve_caller_from_number(container))


@router.get("/v1/calls/{call_id}", response_model=CallResponse, tags=["calls"])
async def get_call(
    call_id: str,
    current_user: UserModel = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
    db: AsyncSession = Depends(get_db_session),
) -> CallResponse:
    call = await db.get(CallModel, call_id)
    if call is None or call.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Call not found")
    return _call_to_response(call, caller_from_number=_resolve_caller_from_number(container))


@router.post("/v1/calls/{call_id}/cancel", response_model=CallResponse, tags=["calls"])
async def cancel_call(
    call_id: str,
    current_user: UserModel = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
    db: AsyncSession = Depends(get_db_session),
) -> CallResponse:
    async with container.runtime_bus.get_call_lock(call_id):
        call = await db.get(CallModel, call_id)
        if call is None or call.user_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Call not found")

        bg_task = _BACKGROUND_CALL_TASKS.pop(call_id, None)
        if bg_task is not None and not bg_task.done():
            bg_task.cancel()

        active_session = container.runtime_bus.get_active_session(call_id)
        if active_session is not None:
            await active_session.request_stop(reason="cancelled")

        if call.vonage_call_uuid and call.status not in {s.value for s in TERMINAL_CALL_STATUSES}:
            with contextlib.suppress(Exception):
                await container.telephony_provider.hangup_call(call.vonage_call_uuid)

        if call.status not in {s.value for s in TERMINAL_CALL_STATUSES}:
            call.status = CallStatus.CANCELLED.value
            call.end_reason = "cancelled"
            call.ended_at = datetime.now(UTC)
            await db.commit()
            await db.refresh(call)

        container.runtime_bus.pop_greeting(call_id)
        container.runtime_bus.publish_event(
            call_id,
            "call.cancelled",
            {"call_id": call_id, "status": call.status},
        )
        return _call_to_response(call, caller_from_number=_resolve_caller_from_number(container))


@router.get("/v1/calls/{call_id}/transcript", response_model=CallTranscriptResponse, tags=["calls"])
async def get_call_transcript(
    call_id: str,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> CallTranscriptResponse:
    call = await db.get(CallModel, call_id)
    if call is None or call.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Call not found")

    consent = await ensure_user_consents(db, current_user.id)
    if not consent.transcript_storage:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Transcript storage consent is disabled for this account",
        )

    res = await db.execute(
        select(TranscriptTurnModel)
        .where(TranscriptTurnModel.call_id == call_id)
        .order_by(TranscriptTurnModel.turn_index.asc(), TranscriptTurnModel.created_at.asc())
    )
    rows = res.scalars().all()
    return CallTranscriptResponse(
        call_id=call_id,
        turns=[
            TranscriptTurnResponse(
                turn_index=r.turn_index,
                speaker=r.speaker,
                language=r.language,
                text=r.text,
                clipped_by_barge_in=r.clipped_by_barge_in,
                played_ms=r.played_ms,
                created_at=r.created_at,
            )
            for r in rows
        ],
    )


@router.get("/v1/calls/{call_id}/events", tags=["calls"])
async def stream_call_events(
    call_id: str,
    request: Request,
    current_user: UserModel = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
    db: AsyncSession = Depends(get_db_session),
) -> StreamingResponse:
    call = await db.get(CallModel, call_id)
    if call is None or call.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Call not found")

    queue = container.runtime_bus.subscribe(call_id)
    terminal_values = {s.value for s in TERMINAL_CALL_STATUSES}

    async def event_stream() -> AsyncIterator[str]:
        try:
            initial = json.dumps(
                {"call_id": call.id, "status": call.status, "end_reason": call.end_reason}
            )
            yield f"event: call.snapshot\ndata: {initial}\n\n"
            if call.status in terminal_values:
                return

            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=15.0)
                    data_json = json.dumps(msg["data"])
                    yield f"event: {msg['event']}\ndata: {data_json}\n\n"
                    if msg["data"].get("status") in terminal_values:
                        break
                except TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            container.runtime_bus.unsubscribe(call_id, queue)

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.get("/v1/me/consents", response_model=ConsentsResponse, tags=["privacy"])
async def get_my_consents(
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> ConsentsResponse:
    consent = await ensure_user_consents(db, current_user.id)
    await db.commit()
    return ConsentsResponse(
        telemetry_metrics=consent.telemetry_metrics,
        transcript_storage=consent.transcript_storage,
        web_grounding=consent.web_grounding,
        updated_at=consent.updated_at,
        type="transcript_storage",
        granted=consent.transcript_storage,
    )


@router.put("/v1/me/consents", response_model=ConsentsResponse, tags=["privacy"])
async def update_my_consents(
    body: ConsentsUpdateRequest,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> ConsentsResponse:
    consent = await ensure_user_consents(db, current_user.id)
    transcript_storage_value = body.transcript_storage
    if transcript_storage_value is None and body.type == "transcript_storage" and body.granted is not None:
        transcript_storage_value = body.granted

    if body.telemetry_metrics is not None:
        consent.telemetry_metrics = body.telemetry_metrics
    if transcript_storage_value is not None:
        consent.transcript_storage = transcript_storage_value
        if not transcript_storage_value:
            await db.execute(
                delete(TranscriptTurnModel).where(TranscriptTurnModel.user_id == current_user.id)
            )
    if body.web_grounding is not None:
        consent.web_grounding = body.web_grounding
    consent.updated_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(consent)
    return ConsentsResponse(
        telemetry_metrics=consent.telemetry_metrics,
        transcript_storage=consent.transcript_storage,
        web_grounding=consent.web_grounding,
        updated_at=consent.updated_at,
        type="transcript_storage",
        granted=consent.transcript_storage,
    )


@router.delete("/v1/me", response_model=DeleteMeResponse, tags=["privacy"])
async def delete_me(
    current_user: UserModel = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
    db: AsyncSession = Depends(get_db_session),
) -> DeleteMeResponse:
    user_hash = current_user.user_hash

    res = await db.execute(select(CallModel.id).where(CallModel.user_id == current_user.id))
    for (call_id,) in res.all():
        bg = _BACKGROUND_CALL_TASKS.pop(call_id, None)
        if bg is not None and not bg.done():
            bg.cancel()
        active = container.runtime_bus.get_active_session(call_id)
        if active is not None:
            await active.request_stop(reason="user_deleted")
        container.runtime_bus.pop_greeting(call_id)

    await db.delete(current_user)
    await db.commit()
    await container.telemetry.delete_user_telemetry(user_hash)

    return DeleteMeResponse(deleted=True, user_hash=user_hash)


@router.get("/v1/insights/latency", response_model=LatencyInsightsResponse, tags=["insights"])
async def get_latency_insights(
    current_user: UserModel = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> LatencyInsightsResponse:
    agent = LatencyDiagnosticianAgent(container.telemetry)
    report = await agent.diagnose(user_hash=current_user.user_hash, limit=200)
    return LatencyInsightsResponse(**report.to_dict())


@router.post("/webhooks/vonage/event", tags=["webhooks"])
async def vonage_event_webhook(
    request: Request,
    authorization: str | None = Header(default=None),
    container: AppContainer = Depends(get_container),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, str]:
    try:
        verify_vonage_webhook_jwt(authorization, container.settings.vonage_webhook_secret)
    except ValueError as exc:
        logger.warning("Vonage webhook JWT verification failed: %s", exc)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    payload = await request.json()
    vonage_uuid = str(payload.get("uuid", "")).strip()
    vonage_status = str(payload.get("status", "")).strip().lower()
    detail = str(payload.get("detail", "") or payload.get("reason", "")).strip()
    logger.info(
        "Vonage event webhook uuid=%s status=%s detail=%s",
        vonage_uuid,
        vonage_status,
        detail,
    )
    if not vonage_uuid:
        return {"status": "ignored"}

    res = await db.execute(select(CallModel).where(CallModel.vonage_call_uuid == vonage_uuid))
    call = res.scalar_one_or_none()
    if call is None:
        return {"status": "unknown_call"}

    status_map = {
        "started": CallStatus.DIALING.value,
        "ringing": CallStatus.RINGING.value,
        "answered": CallStatus.ANSWERED.value,
        "completed": CallStatus.COMPLETED.value,
        "failed": CallStatus.FAILED.value,
        "rejected": CallStatus.FAILED.value,
        "busy": CallStatus.FAILED.value,
        "timeout": CallStatus.FAILED.value,
        "unanswered": CallStatus.FAILED.value,
        "cancelled": CallStatus.CANCELLED.value,
    }
    mapped = status_map.get(vonage_status)
    if mapped and call.status not in {s.value for s in TERMINAL_CALL_STATUSES}:
        call.status = mapped
        if mapped in {s.value for s in TERMINAL_CALL_STATUSES}:
            call.ended_at = datetime.now(UTC)
            reason_suffix = f":{detail}" if detail else ""
            call.end_reason = call.end_reason or f"vonage:{vonage_status}{reason_suffix}"
        await db.commit()
        container.runtime_bus.publish_event(
            call.id,
            "call.status",
            {
                "call_id": call.id,
                "status": call.status,
                "vonage_status": vonage_status,
                "end_reason": call.end_reason,
            },
        )

    return {"status": "ok"}


@router.websocket("/v1/voice/ws/{call_id}")
async def voice_ws_endpoint(websocket: WebSocket, call_id: str) -> None:
    await handle_voice_websocket(websocket, call_id)

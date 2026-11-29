from __future__ import annotations

import contextlib
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect
from sqlalchemy import select

from app.domain.entities import CallKind, CallRecord, CallStatus, VoiceLanguage
from app.persistence.database import (
    CallModel,
    ConsentModel,
    TranscriptTurnModel,
    get_scenario,
    resolve_call_persona,
)
from app.voice.session import CallSession, VoiceTransport


class FastAPIWebSocketTransport(VoiceTransport):
    """Adapter bridging Starlette/FastAPI WebSocket to VoiceTransport."""

    def __init__(self, websocket: WebSocket) -> None:
        self._ws = websocket

    async def receive(self) -> dict[str, Any]:
        return await self._ws.receive()

    async def send_bytes(self, data: bytes) -> None:
        await self._ws.send_bytes(data)

    async def send_text(self, data: str) -> None:
        await self._ws.send_text(data)

    async def close(self, code: int = 1000) -> None:
        with contextlib.suppress(Exception):
            await self._ws.close(code=code)


async def handle_voice_websocket(websocket: WebSocket, call_id: str) -> None:
    """FastAPI WebSocket entrypoint for Vonage audio gateway `/v1/voice/ws/{call_id}`."""
    container = websocket.app.state.container
    settings = container.settings

    async with container.runtime_bus.get_call_lock(call_id):
        async with container.db.session_factory() as db_sess:
            call_row = await db_sess.get(CallModel, call_id)
            if call_row is None:
                await websocket.close(code=4404)
                return

            call_row.status = CallStatus.ANSWERED.value
            await db_sess.commit()

            consent_res = await db_sess.execute(
                select(ConsentModel).where(ConsentModel.user_id == call_row.user_id)
            )
            consent = consent_res.scalar_one_or_none()
            store_transcripts = bool(consent and consent.transcript_storage)
            telemetry_enabled = True if consent is None else bool(consent.telemetry_metrics)

            resolved_persona = resolve_call_persona(call_row)
            call_record = CallRecord(
                id=call_row.id,
                user_id=call_row.user_id,
                user_hash=call_row.user_hash,
                phone_number_masked=call_row.phone_masked,
                persona_id=call_row.persona_id,
                scenario_id=call_row.scenario_id,
                language=VoiceLanguage(call_row.language),
                kind=CallKind(call_row.kind),
                status=CallStatus(call_row.status),
                city=call_row.city,
                custom_context=call_row.custom_context,
                alibi_text=call_row.alibi_text,
                delay_seconds=call_row.delay_seconds,
                vonage_call_uuid=call_row.vonage_call_uuid,
            )

    await websocket.accept()
    transport = FastAPIWebSocketTransport(websocket)

    async def _persist_finished(session: CallSession) -> None:
        async with container.runtime_bus.get_call_lock(session.call.id):
            async with container.db.session_factory() as db_sess:
                row = await db_sess.get(CallModel, session.call.id)
                if row is not None:
                    row.status = session.call.status.value
                    row.started_at = session.call.started_at
                    row.ended_at = session.call.ended_at
                    row.duration_ms = session.call.duration_ms
                    row.end_reason = session.call.end_reason
                if session.store_transcripts:
                    for t in session.transcript_turns:
                        db_sess.add(
                            TranscriptTurnModel(
                                call_id=t.call_id,
                                user_id=session.call.user_id,
                                turn_index=t.turn_index,
                                speaker=t.speaker,
                                language=t.language,
                                text=t.text,
                                clipped_by_barge_in=t.clipped_by_barge_in,
                                played_ms=t.played_ms,
                            )
                        )
                await db_sess.commit()

    voice_session = CallSession(
        call=call_record,
        persona=resolved_persona,
        scenario=get_scenario(call_record.scenario_id),
        speech_provider=container.speech_provider,
        llm_provider=container.llm_provider,
        telemetry=container.telemetry,
        runtime_bus=container.runtime_bus,
        transport=transport,
        sample_rate=settings.audio_sample_rate,
        gemini_model=settings.gemini_primary_model,
        thinking_budget=settings.gemini_thinking_budget,
        speculative_threshold=settings.speculative_vad_threshold,
        commit_threshold=settings.commit_vad_threshold,
        abort_threshold=settings.abort_vad_threshold,
        store_transcripts=store_transcripts,
        telemetry_enabled=telemetry_enabled,
        on_call_finished=_persist_finished,
    )

    with contextlib.suppress(WebSocketDisconnect):
        await voice_session.run()

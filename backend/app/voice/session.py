from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any

from app.core.runtime_bus import GreetingArtifact, InMemoryRuntimeBus
from app.domain.entities import (
    CallEventMetric,
    CallRecord,
    CallStatus,
    CallSummaryMetric,
    EscapeScenario,
    LLMRequestMetric,
    Persona,
    STTSessionMetric,
    TranscriptTurn,
    TTSRequestMetric,
    TurnMetric,
    VoiceLanguage,
)
from app.domain.ports import (
    LLMStreamChunk,
    LLMStreamProvider,
    LLMUsageSnapshot,
    SpeechProvider,
    STTEvent,
    TelemetrySink,
    TTSStreamSession,
)
from app.persistence.database import resolve_voice_id
from app.voice.audio_dynamics import StreamingAudioDynamicsProcessor, process_utterance_pcm
from app.voice.chunker import AdaptiveSentenceChunker
from app.voice.clock import TurnClock
from app.voice.pacer import MonotonicAudioPacer
from app.voice.prompts import (
    build_closing_farewell,
    build_escape_system_prompt,
    build_opening_greeting,
    build_opening_greeting_prompt,
    extract_clean_motivation,
)
from app.voice.speculative_turn_manager import (
    SpeculativeDecision,
    SpeculativeState,
    SpeculativeTurnManager,
)
from app.voice.voice_profile import (
    apply_gradium_prosody,
    resolve_persona_tts_config,
    resolve_persona_tts_model,
    sanitize_spoken_script,
)

logger = logging.getLogger("uvicorn.error")


class VoiceTransport(contextlib.AbstractAsyncContextManager["VoiceTransport"]):
    """Minimal WebSocket transport interface decouples CallSession from FastAPI WebSocket."""

    async def receive(self) -> dict[str, Any]:
        raise NotImplementedError

    async def send_bytes(self, data: bytes) -> None:
        raise NotImplementedError

    async def send_text(self, data: str) -> None:
        raise NotImplementedError

    async def close(self, code: int = 1000) -> None:
        raise NotImplementedError

    async def __aexit__(self, *args: object) -> None:
        return None


class CallSession:
    """Orchestrates a single live Vonage <-> Gradium <-> Gemini voice call."""

    def __init__(
        self,
        call: CallRecord,
        persona: Persona,
        scenario: EscapeScenario,
        speech_provider: SpeechProvider,
        llm_provider: LLMStreamProvider,
        telemetry: TelemetrySink,
        runtime_bus: InMemoryRuntimeBus,
        transport: VoiceTransport,
        *,
        sample_rate: int = 16000,
        gemini_model: str = "gemini-3.5-flash-lite",
        thinking_budget: int = 0,
        speculative_threshold: float = 0.55,
        commit_threshold: float = 0.80,
        abort_threshold: float = 0.40,
        store_transcripts: bool = False,
        telemetry_enabled: bool = True,
        on_call_finished: Callable[[CallSession], Awaitable[None]] | None = None,
    ) -> None:
        self.call = call
        self.persona = persona
        self.scenario = scenario
        self.speech_provider = speech_provider
        self.llm_provider = llm_provider
        self.telemetry = telemetry
        self.runtime_bus = runtime_bus
        self.transport = transport

        self.sample_rate = sample_rate
        self.gemini_model = gemini_model
        self.thinking_budget = thinking_budget
        self.abort_threshold = abort_threshold
        self.store_transcripts = store_transcripts
        self.telemetry_enabled = telemetry_enabled
        self._on_call_finished = on_call_finished

        self.voice_id = resolve_voice_id(persona, call.language)
        self._voice_emotion = persona.voice_style or persona.default_tone or "URGENT"
        self.tts_json_config = resolve_persona_tts_config(
            persona, call.language, sample_rate=sample_rate
        )
        self._tts_model_name = resolve_persona_tts_model(persona)
        self.system_prompt = build_escape_system_prompt(
            persona=persona,
            scenario=scenario,
            language=call.language,
            city=call.city,
            alibi_text=call.alibi_text or scenario.default_alibi_prompts.get(call.language.value, ""),
            custom_context=call.custom_context,
        )

        self.pacer = MonotonicAudioPacer(
            sample_rate=sample_rate,
            send_audio=self.transport.send_bytes,
            send_control=self._send_control_json,
        )
        self.messages: list[dict[str, str]] = []
        self.transcript_turns: list[TranscriptTurn] = []

        self._stop_event = asyncio.Event()
        self._turn_index = 0
        self._active_turn_task: asyncio.Task[None] | None = None
        self._active_turn_id: str = ""
        self._active_assistant_text: str = ""
        self._active_assistant_audio_ms: float = 0.0
        self._active_turn_metric: TurnMetric | None = None
        self._active_transcript_turn: TranscriptTurn | None = None
        self._last_partial_transcript: str = ""
        self._end_reason: str = "caller_hangup"
        self._greeting_ttfa_ms: float = 0.0
        self._barge_in_count: int = 0
        self._stt_frames_sent: int = 0
        self._stt_audio_ms: float = 0.0
        self._stt_vad_count: int = 0
        self._stt_partials_count: int = 0
        self._stt_finals_count: int = 0
        self._call_started_ns: int = 0
        self._last_speech_activity_ns: int = 0
        self._prewarmed_tts_task: asyncio.Task[TTSStreamSession] | None = None
        self._prewarmed_tts_started_ns: int = 0

        self._committed_chunk_queue: asyncio.Queue[LLMStreamChunk | None] = asyncio.Queue()
        self._spec_manager = SpeculativeTurnManager(
            llm_stream_factory=self._make_llm_stream,
            on_chunk=self._on_speculative_committed_chunk,
            speculative_threshold=speculative_threshold,
            commit_threshold=commit_threshold,
            abort_threshold=abort_threshold,
        )

    def _shape_tts_text(self, text: str) -> str:
        return apply_gradium_prosody(
            text,
            voice=self._voice_emotion,
            age=self.persona.age,
            language=self.call.language,
        )

    async def _send_control_json(self, payload: dict[str, str]) -> None:
        await self.transport.send_text(json.dumps(payload))

    def _emit_telemetry(self, table: str, row: dict[str, Any]) -> None:
        if not self.telemetry_enabled:
            return
        self.telemetry.emit(table, row)

    async def request_stop(self, reason: str = "cancelled") -> None:
        self._end_reason = reason
        self._stop_event.set()
        with contextlib.suppress(Exception):
            await self.transport.close(1000)

    async def run(self) -> None:
        """Execute the full live voice session with guaranteed telemetry cleanup."""
        self._call_started_ns = time.monotonic_ns()
        self.call.started_at = datetime.now(UTC)
        self.call.status = CallStatus.ANSWERED
        self.runtime_bus.register_active_session(self.call.id, self)
        self.runtime_bus.publish_event(
            self.call.id,
            "call.status",
            {"call_id": self.call.id, "status": self.call.status.value},
        )
        self._emit_telemetry(
            "call_events",
            asdict(
                CallEventMetric.from_dict(
                    self.call.id, self.call.user_hash, "call.answered", {"language": self.call.language.value}
                )
            ),
        )

        stt_session = None
        try:
            stt_session = await self.speech_provider.open_stt_stream(
                self.call.language, sample_rate=self.sample_rate
            )
            self.pacer.start()
            await self._play_initial_greeting()

            async with asyncio.TaskGroup() as tg:
                tg.create_task(self._ws_inbound_loop(stt_session))
                tg.create_task(self._stt_event_loop(stt_session))
                tg.create_task(self._stop_watcher(tg))
        except* asyncio.CancelledError:
            pass
        except* Exception as eg:
            logger.error("CallSession error for call=%s: %s", self.call.id, eg.exceptions[0])
            self._end_reason = f"error:{type(eg.exceptions[0]).__name__}"
            self.call.status = CallStatus.FAILED
        finally:
            await self._finalize_session(stt_session)

    async def _stop_watcher(self, _tg: asyncio.TaskGroup) -> None:
        await self._stop_event.wait()
        raise asyncio.CancelledError

    async def _play_initial_greeting(self) -> None:
        self.call.status = CallStatus.GREETING
        self.runtime_bus.publish_event(
            self.call.id,
            "call.status",
            {"call_id": self.call.id, "status": self.call.status.value},
        )
        start_ns = time.monotonic_ns()
        artifact: GreetingArtifact | None = self.runtime_bus.pop_greeting(self.call.id)

        if artifact is not None:
            greeting_text = artifact.greeting_text
            pcm_bytes = artifact.pcm_bytes
            self._greeting_ttfa_ms = round((time.monotonic_ns() - start_ns) / 1_000_000.0, 3)
        else:
            situation = (
                extract_clean_motivation(self.call.custom_context)
                or extract_clean_motivation(self.call.alibi_text)
                or self.scenario.default_alibi_prompts.get(self.call.language.value, "")
            )
            greeting_text = ""
            if hasattr(self.llm_provider, "generate_preview_script"):
                try:
                    sys_p, usr_p = build_opening_greeting_prompt(
                        persona=self.persona,
                        language=self.call.language,
                        situation=situation,
                    )
                    raw = await asyncio.wait_for(
                        self.llm_provider.generate_preview_script(
                            system_prompt=sys_p,
                            user_prompt=usr_p,
                            model=self.gemini_model,
                        ),
                        timeout=2.2,
                    )
                    greeting_text = sanitize_spoken_script(raw)
                except Exception:
                    greeting_text = ""
            if not greeting_text:
                greeting_text = build_opening_greeting(self.call.language, situation)
            pcm_bytes = await self.speech_provider.synthesize_once(
                self._shape_tts_text(greeting_text),
                self.call.language,
                self.voice_id,
                sample_rate=self.sample_rate,
                json_config=self.tts_json_config,
                model_name=self._tts_model_name,
            )
            pcm_bytes = process_utterance_pcm(
                pcm_bytes,
                sample_rate=self.sample_rate,
                voice=self._voice_emotion,
                age=self.persona.age,
            )
            self._greeting_ttfa_ms = round((time.monotonic_ns() - start_ns) / 1_000_000.0, 3)

        self._turn_index += 1
        self._active_assistant_text = greeting_text
        self._active_assistant_audio_ms = self._pcm_duration_ms(len(pcm_bytes))
        logger.info(
            "Playing initial greeting call=%s voice=%s pcm_bytes=%d duration_ms=%.1f ttfa_ms=%.1f",
            self.call.id,
            self.voice_id,
            len(pcm_bytes),
            self._active_assistant_audio_ms,
            self._greeting_ttfa_ms,
        )
        self.pacer.reset_turn_tracking()
        await self.pacer.enqueue_pcm(pcm_bytes)
        await self.pacer.mark_end_of_turn()

        self.messages.append({"role": "assistant", "content": greeting_text})
        turn_record = TranscriptTurn(
            call_id=self.call.id,
            turn_id=f"{self.call.id}-t{self._turn_index}",
            turn_index=self._turn_index,
            user_hash=self.call.user_hash,
            speaker="assistant",
            language=self.call.language.value,
            text=greeting_text,
            played_ms=self._active_assistant_audio_ms,
        )
        self._active_transcript_turn = turn_record
        self.transcript_turns.append(turn_record)

        self.call.status = CallStatus.IN_CONVERSATION
        self.runtime_bus.publish_event(
            self.call.id,
            "call.status",
            {
                "call_id": self.call.id,
                "status": self.call.status.value,
                "greeting_ttfa_ms": self._greeting_ttfa_ms,
            },
        )

    async def _ws_inbound_loop(self, stt_session: Any) -> None:
        while not self._stop_event.is_set():
            try:
                msg = await self.transport.receive()
            except Exception:
                self._stop_event.set()
                break

            msg_type = msg.get("type")
            if msg_type == "websocket.disconnect":
                self._end_reason = self._end_reason or "caller_hangup"
                self._stop_event.set()
                break

            binary_data = msg.get("bytes")
            if binary_data:
                self._stt_frames_sent += 1
                self._stt_audio_ms += self._pcm_duration_ms(len(binary_data))
                await stt_session.send_audio(binary_data)
                continue

            text_data = msg.get("text")
            if text_data:
                await self._handle_ws_text_control(text_data)

    async def _handle_ws_text_control(self, text_data: str) -> None:
        try:
            payload = json.loads(text_data)
        except json.JSONDecodeError:
            return
        event_name = payload.get("event")
        if event_name == "websocket:cleared":
            ack_ms = self.pacer.on_websocket_cleared()
            if self._active_turn_metric is not None:
                self._active_turn_metric.barge_in_clear_ack_ms = ack_ms
            self.runtime_bus.publish_event(
                self.call.id,
                "voice.barge_in_cleared",
                {"call_id": self.call.id, "clear_ack_ms": ack_ms},
            )
            self._emit_telemetry(
                "call_events",
                asdict(
                    CallEventMetric.from_dict(
                        self.call.id,
                        self.call.user_hash,
                        "barge_in.cleared",
                        {"clear_ack_ms": ack_ms},
                    )
                ),
            )
        elif event_name == "websocket:dtmf":
            digit = str(payload.get("digit", ""))
            self.runtime_bus.publish_event(
                self.call.id, "voice.dtmf", {"call_id": self.call.id, "digit": digit}
            )

    async def _stt_event_loop(self, stt_session: Any) -> None:
        async for event in stt_session.events():
            if self._stop_event.is_set():
                break

            if event.kind == "vad":
                self._stt_vad_count += 1
                if event.inactivity_prob < self.abort_threshold and event.raw.get("speech_detected", False):
                    self._last_speech_activity_ns = time.monotonic_ns()
                    if self.pacer.is_speaking and not self.pacer.is_clearing:
                        await self._handle_barge_in()

                decision = await self._spec_manager.on_vad_probability(
                    event.inactivity_prob, self._last_partial_transcript
                )
                if decision.state == SpeculativeState.SPECULATING:
                    self._ensure_prewarmed_tts()
                elif decision.state == SpeculativeState.COMMITTED and (
                    self._active_turn_task is None or self._active_turn_task.done()
                ):
                    self._last_partial_transcript = ""
                    self._launch_committed_turn(decision)

            elif event.kind == "partial":
                self._stt_partials_count += 1
                if event.text.strip():
                    self._last_partial_transcript = event.text.strip()
                    self._last_speech_activity_ns = time.monotonic_ns()
                    if self.pacer.is_speaking and not self.pacer.is_clearing:
                        await self._handle_barge_in()

            elif event.kind == "final":
                self._stt_finals_count += 1
                final_text = event.text.strip()
                if not final_text:
                    continue
                if self.pacer.is_speaking and not self.pacer.is_clearing:
                    await self._handle_barge_in()

                self._last_partial_transcript = final_text
                decision = await self._spec_manager.on_final_transcript(final_text)
                if decision.state == SpeculativeState.COMMITTED and (
                    self._active_turn_task is None or self._active_turn_task.done()
                ):
                    self._launch_committed_turn(decision)
                self._last_partial_transcript = ""

    async def _handle_barge_in(self) -> None:
        """Interrupt active AI audio output and clip stored assistant transcript."""
        self._barge_in_count += 1
        await self.pacer.barge_in()

        if self._active_turn_task is not None and not self._active_turn_task.done():
            self._active_turn_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._active_turn_task
            self._active_turn_task = None

        await self._spec_manager.reset_turn()

        if self._active_transcript_turn is not None and self._active_assistant_text:
            clipped = self.pacer.get_spoken_prefix(
                self._active_assistant_text, self._active_assistant_audio_ms
            )
            self._active_transcript_turn.text = clipped
            self._active_transcript_turn.clipped_by_barge_in = True
            self._active_transcript_turn.played_ms = self.pacer.played_ms
            if self.messages and self.messages[-1]["role"] == "assistant":
                self.messages[-1]["content"] = clipped or "[interrupted]"

        if self._active_turn_metric is not None:
            self._active_turn_metric.barge_in_occurred = True

        self.runtime_bus.publish_event(
            self.call.id,
            "voice.barge_in",
            {"call_id": self.call.id, "played_ms": self.pacer.played_ms},
        )

    def _make_llm_stream(self, user_transcript: str) -> AsyncIterator[LLMStreamChunk]:
        history = [*self.messages, {"role": "user", "content": user_transcript}]
        return self.llm_provider.stream_reply(
            system_prompt=self.system_prompt,
            messages=history,
            model=self.gemini_model,
            thinking_budget=self.thinking_budget,
            enable_end_call_tool=True,
        )

    async def _on_speculative_committed_chunk(self, chunk: LLMStreamChunk) -> None:
        await self._committed_chunk_queue.put(chunk)
        if chunk.is_final:
            await self._committed_chunk_queue.put(None)

    def _drain_committed_queue_nowait(self) -> None:
        while not self._committed_chunk_queue.empty():
            try:
                self._committed_chunk_queue.get_nowait()
            except asyncio.QueueEmpty:
                break

    def _ensure_prewarmed_tts(self) -> None:
        """Open a Gradium TTS WebSocket during speculative VAD so commit pays ~0ms connect time."""
        now_ns = time.monotonic_ns()
        if self._prewarmed_tts_task is not None:
            age_s = (now_ns - self._prewarmed_tts_started_ns) / 1_000_000_000.0
            if not self._prewarmed_tts_task.cancelled() and age_s < 20.0:
                if not self._prewarmed_tts_task.done() or self._prewarmed_tts_task.exception() is None:
                    return
            # Stale or failed prewarmed stream -> retire it asynchronously before opening a fresh one.
            stale = self._prewarmed_tts_task
            self._prewarmed_tts_task = None
            asyncio.create_task(self._dispose_tts_task(stale))

        self._prewarmed_tts_started_ns = now_ns
        self._prewarmed_tts_task = asyncio.create_task(
            self.speech_provider.open_tts_stream(
                self.call.language,
                self.voice_id,
                sample_rate=self.sample_rate,
                json_config=self.tts_json_config,
                model_name=self._tts_model_name,
            )
        )

    async def _dispose_tts_task(self, task: asyncio.Task[TTSStreamSession]) -> None:
        if not task.done():
            task.cancel()
        with contextlib.suppress(Exception, asyncio.CancelledError):
            stream = await task
            await stream.close()

    async def _acquire_tts_stream(self, clock: TurnClock) -> TTSStreamSession:
        """Return pre-warmed TTS stream if healthy, else open one on demand; record `tts_ws_connect` span."""
        clock.start_span("tts_ws_connect", provider="gradium")
        task = self._prewarmed_tts_task
        started_ns = self._prewarmed_tts_started_ns
        self._prewarmed_tts_task = None
        self._prewarmed_tts_started_ns = 0

        if task is not None:
            age_s = (time.monotonic_ns() - started_ns) / 1_000_000_000.0
            if age_s < 20.0:
                try:
                    stream = await task
                    clock.end_span("tts_ws_connect", metadata_json='{"prewarmed":true}')
                    return stream
                except Exception as exc:
                    logger.warning("Pre-warmed TTS stream failed, opening fresh stream: %s", exc)
            else:
                asyncio.create_task(self._dispose_tts_task(task))

        stream = await self.speech_provider.open_tts_stream(
            self.call.language,
            self.voice_id,
            sample_rate=self.sample_rate,
            json_config=self.tts_json_config,
            model_name=self._tts_model_name,
        )
        clock.end_span("tts_ws_connect", metadata_json='{"prewarmed":false}')
        return stream

    async def _close_prewarmed_tts(self) -> None:
        task = self._prewarmed_tts_task
        self._prewarmed_tts_task = None
        self._prewarmed_tts_started_ns = 0
        if task is not None:
            await self._dispose_tts_task(task)

    def _launch_committed_turn(self, decision: SpeculativeDecision) -> None:
        commit_ns = time.monotonic_ns()
        if self._last_speech_activity_ns > 0:
            endpoint_ms = round(max(0.0, (commit_ns - self._last_speech_activity_ns) / 1_000_000.0), 3)
        else:
            endpoint_ms = decision.speculative_saved_ms
        self._last_speech_activity_ns = 0
        logger.info(
            "Launching committed turn call=%s spec_hit=%s endpoint_ms=%.1f saved_ms=%.1f user_text=%r",
            self.call.id,
            decision.speculative_hit,
            endpoint_ms,
            decision.speculative_saved_ms,
            decision.transcript_used[:120],
        )
        self._active_turn_task = asyncio.create_task(
            self._execute_committed_turn(decision, endpoint_ms=endpoint_ms)
        )

    async def _execute_committed_turn(
        self, decision: SpeculativeDecision, *, endpoint_ms: float = 0.0
    ) -> None:
        user_text = decision.transcript_used.strip()
        self._turn_index += 1
        turn_id = f"{self.call.id}-t{self._turn_index}"
        self._active_turn_id = turn_id
        clock = TurnClock(call_id=self.call.id, turn_id=turn_id, user_hash=self.call.user_hash)
        clock.mark("turn_start")
        if endpoint_ms > 0.0:
            clock.record_span("endpoint", endpoint_ms, provider="gradium")

        self.messages.append({"role": "user", "content": user_text})
        user_turn = TranscriptTurn(
            call_id=self.call.id,
            turn_id=f"{turn_id}-u",
            turn_index=self._turn_index,
            user_hash=self.call.user_hash,
            speaker="user",
            language=self.call.language.value,
            text=user_text,
        )
        self.transcript_turns.append(user_turn)
        if self.store_transcripts:
            self._emit_telemetry("transcript_turns", asdict(user_turn))

        turn_metric = TurnMetric(
            call_id=self.call.id,
            turn_id=turn_id,
            turn_index=self._turn_index,
            user_hash=self.call.user_hash,
            language=self.call.language.value,
            endpoint_ms=endpoint_ms,
            speculative_triggered=decision.speculative_triggered,
            speculative_hit=decision.speculative_hit,
            speculative_saved_ms=decision.speculative_saved_ms,
        )
        self._active_turn_metric = turn_metric

        chunker = AdaptiveSentenceChunker(min_first_words=5, max_first_words=7)
        tts_session = await self._acquire_tts_stream(clock)
        self.pacer.reset_turn_tracking()
        self._active_assistant_text = ""
        self._active_assistant_audio_ms = 0.0

        assistant_turn = TranscriptTurn(
            call_id=self.call.id,
            turn_id=f"{turn_id}-a",
            turn_index=self._turn_index,
            user_hash=self.call.user_hash,
            speaker="assistant",
            language=self.call.language.value,
            text="",
        )
        self._active_transcript_turn = assistant_turn
        self.transcript_turns.append(assistant_turn)

        tts_first_chunk_ms = 0.0
        tts_audio_bytes = 0
        tts_chunks = 0
        tts_flushes = 0
        llm_ttft_ms = 0.0
        usage = LLMUsageSnapshot()
        tool_called = ""
        full_text_parts: list[str] = []

        async def _pump_tts_audio() -> None:
            nonlocal tts_first_chunk_ms, tts_audio_bytes, tts_chunks
            clock.start_span("tts_ttfb", provider="gradium")
            first_audio = True
            stream_dsp = StreamingAudioDynamicsProcessor(
                sample_rate=self.sample_rate,
                voice=self._voice_emotion,
                age=self.persona.age,
            )
            async for audio_chunk in tts_session.audio_chunks():
                if first_audio:
                    first_audio = False
                    span = clock.end_span("tts_ttfb")
                    tts_first_chunk_ms = span.duration_ms if span else clock.since_origin_ms()
                if audio_chunk.pcm_bytes:
                    shaped_pcm = stream_dsp.process_chunk(audio_chunk.pcm_bytes)
                    if not shaped_pcm:
                        continue
                    tts_chunks += 1
                    tts_audio_bytes += len(shaped_pcm)
                    self._active_assistant_audio_ms += self._pcm_duration_ms(len(shaped_pcm))
                    await self.pacer.enqueue_pcm(
                        shaped_pcm, word_timestamps=audio_chunk.word_timestamps
                    )
            await self.pacer.mark_end_of_turn()

        tts_reader_task = asyncio.create_task(_pump_tts_audio())
        clock.start_span("llm_ttft", provider="gemini")
        first_token = True

        try:
            while True:
                chunk = await self._committed_chunk_queue.get()
                if chunk is None:
                    break

                if chunk.tool_call_name == "end_call":
                    tool_called = "end_call"

                if chunk.text_delta:
                    if first_token:
                        first_token = False
                        span = clock.end_span("llm_ttft")
                        llm_ttft_ms = span.duration_ms if span else clock.since_origin_ms()

                    full_text_parts.append(chunk.text_delta)
                    for ready_chunk in chunker.feed(chunk.text_delta):
                        await tts_session.send_text(self._shape_tts_text(ready_chunk))
                        await tts_session.flush()
                        tts_flushes += 1

                if chunk.usage is not None:
                    usage = chunk.usage

            for tail_chunk in chunker.flush():
                await tts_session.send_text(self._shape_tts_text(tail_chunk))
                await tts_session.flush()
                tts_flushes += 1

            # Guarantee a spoken closing farewell ('Görüşürüz, bekliyorum' / localized) if LLM called `end_call` silently.
            if tool_called == "end_call" and not "".join(full_text_parts).strip():
                farewell = build_closing_farewell(self.call.language)
                full_text_parts.append(farewell)
                await tts_session.send_text(self._shape_tts_text(farewell))
                await tts_session.flush()
                tts_flushes += 1

            await tts_session.end_stream()
            await tts_reader_task

            full_text = "".join(full_text_parts).strip()
            if not assistant_turn.clipped_by_barge_in:
                assistant_turn.text = full_text
            self._active_assistant_text = full_text
            self.messages.append({"role": "assistant", "content": full_text})

            total_turn_ms = clock.since_origin_ms()
            turn_metric.llm_ttft_ms = llm_ttft_ms
            turn_metric.thinking_ms = usage.thinking_ms
            turn_metric.tts_ttfb_ms = tts_first_chunk_ms
            turn_metric.total_turn_ms = total_turn_ms

            self._emit_telemetry("turn_summary", asdict(turn_metric))
            self._emit_telemetry(
                "llm_requests",
                asdict(
                    LLMRequestMetric(
                        call_id=self.call.id,
                        turn_id=turn_id,
                        user_hash=self.call.user_hash,
                        model=self.gemini_model,
                        provider="gemini",
                        thinking_budget=self.thinking_budget,
                        ttft_ms=llm_ttft_ms,
                        thinking_ms=usage.thinking_ms,
                        total_ms=total_turn_ms,
                        input_tokens=usage.input_tokens,
                        cached_tokens=usage.cached_tokens,
                        output_tokens=usage.output_tokens,
                        thoughts_tokens=usage.thoughts_tokens,
                        tool_called=tool_called,
                    )
                ),
            )
            self._emit_telemetry(
                "tts_requests",
                asdict(
                    TTSRequestMetric(
                        call_id=self.call.id,
                        turn_id=turn_id,
                        user_hash=self.call.user_hash,
                        provider="gradium",
                        voice_id=self.voice_id,
                        language=self.call.language.value,
                        sample_rate=self.sample_rate,
                        ttfb_ms=tts_first_chunk_ms,
                        total_ms=total_turn_ms,
                        characters=len(full_text),
                        audio_bytes=tts_audio_bytes,
                        audio_ms=self._active_assistant_audio_ms,
                        chunks_count=tts_chunks,
                        flushes_count=tts_flushes,
                    )
                ),
            )
            for span in clock.spans:
                self._emit_telemetry("spans", asdict(span))

            if self.store_transcripts and not assistant_turn.clipped_by_barge_in:
                self._emit_telemetry("transcript_turns", asdict(assistant_turn))

            logger.info(
                "Completed turn call=%s turn=%d llm_ttft_ms=%.1f tts_ttfb_ms=%.1f total_ms=%.1f tts_bytes=%d reply=%r",
                self.call.id,
                self._turn_index,
                llm_ttft_ms,
                tts_first_chunk_ms,
                total_turn_ms,
                tts_audio_bytes,
                full_text[:120],
            )
            if tool_called == "end_call":
                await self.pacer.wait_until_drained()
                await self.request_stop(reason="llm_end_call")

        except asyncio.CancelledError:
            if not tts_reader_task.done():
                tts_reader_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await tts_reader_task
            raise
        except Exception as exc:
            logger.error("Committed turn failed call=%s: %s", self.call.id, exc)
            if not tts_reader_task.done():
                tts_reader_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await tts_reader_task
        finally:
            await tts_session.close()
            await self._spec_manager.reset_turn()
            self._drain_committed_queue_nowait()
            if self._active_turn_task is asyncio.current_task():
                self._active_turn_task = None

    async def _finalize_session(self, stt_session: Any) -> None:
        cleanup_task = asyncio.create_task(self._finalize_session_inner(stt_session))
        try:
            await asyncio.shield(cleanup_task)
        except asyncio.CancelledError:
            # Allow shielded cleanup (telemetry flush + DB persistence) to finish even if ASGI cancels the WS task.
            pass

    async def _finalize_session_inner(self, stt_session: Any) -> None:
        if self._active_turn_task is not None and not self._active_turn_task.done():
            self._active_turn_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._active_turn_task
        with contextlib.suppress(Exception):
            await self._close_prewarmed_tts()
        with contextlib.suppress(Exception):
            await self.pacer.stop()
        if stt_session is not None:
            with contextlib.suppress(Exception):
                await stt_session.close()
        with contextlib.suppress(Exception):
            await self._spec_manager.reset_turn()
        self._drain_committed_queue_nowait()

        self.runtime_bus.unregister_active_session(self.call.id)

        duration_ms = round(max(0.0, (time.monotonic_ns() - self._call_started_ns) / 1_000_000.0), 3)
        self.call.ended_at = datetime.now(UTC)
        self.call.duration_ms = int(round(duration_ms))
        self.call.end_reason = self._end_reason
        if self.call.status != CallStatus.FAILED:
            self.call.status = (
                CallStatus.CANCELLED
                if self._end_reason == "cancelled"
                else CallStatus.COMPLETED
            )

        self._emit_telemetry(
            "stt_sessions",
            asdict(
                STTSessionMetric(
                    call_id=self.call.id,
                    user_hash=self.call.user_hash,
                    provider="gradium",
                    language=self.call.language.value,
                    sample_rate=self.sample_rate,
                    frames_sent=self._stt_frames_sent,
                    audio_ms=self._stt_audio_ms,
                    vad_events_count=self._stt_vad_count,
                    partials_count=self._stt_partials_count,
                    finals_count=self._stt_finals_count,
                )
            ),
        )
        self._emit_telemetry(
            "call_summary",
            asdict(
                CallSummaryMetric(
                    call_id=self.call.id,
                    user_hash=self.call.user_hash,
                    persona_id=self.persona.id,
                    scenario_id=self.scenario.id,
                    language=self.call.language.value,
                    status=self.call.status.value,
                    end_reason=self._end_reason,
                    duration_ms=duration_ms,
                    turns_count=self._turn_index,
                    greeting_ttfa_ms=self._greeting_ttfa_ms,
                    speculative_hits=self._spec_manager.speculative_hit_count,
                    speculative_aborts=self._spec_manager.speculative_aborted_count,
                    barge_ins=self._barge_in_count,
                )
            ),
        )
        self._emit_telemetry(
            "call_events",
            asdict(
                CallEventMetric.from_dict(
                    self.call.id,
                    self.call.user_hash,
                    f"call.{self.call.status.value}",
                    {"end_reason": self._end_reason, "duration_ms": duration_ms},
                )
            ),
        )

        # Persist clipped transcript turns when transcript storage consent is enabled.
        if self.store_transcripts:
            for t in self.transcript_turns:
                if t.clipped_by_barge_in or t.turn_index == 1:
                    self._emit_telemetry("transcript_turns", asdict(t))

        self.runtime_bus.publish_event(
            self.call.id,
            f"call.{self.call.status.value}",
            {
                "call_id": self.call.id,
                "status": self.call.status.value,
                "end_reason": self._end_reason,
                "duration_ms": self.call.duration_ms,
            },
        )
        with contextlib.suppress(Exception):
            await asyncio.shield(self.telemetry.flush())

        if self._on_call_finished is not None:
            persist_task = asyncio.create_task(self._on_call_finished(self))
            with contextlib.suppress(Exception, asyncio.CancelledError):
                await asyncio.shield(persist_task)

    def _pcm_duration_ms(self, num_bytes: int) -> float:
        bytes_per_ms = (self.sample_rate * 2) / 1000.0
        if bytes_per_ms <= 0:
            return 0.0
        return round(num_bytes / bytes_per_ms, 3)

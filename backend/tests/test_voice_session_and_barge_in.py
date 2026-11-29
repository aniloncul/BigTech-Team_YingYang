from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from app.agents.escape_context_agent import EscapeContextAgent
from app.agents.latency_diagnostician_agent import LatencyDiagnosticianAgent
from app.core.runtime_bus import InMemoryRuntimeBus
from app.domain.entities import CallRecord, CallStatus, VoiceLanguage
from app.domain.ports import SearchGroundingProvider, SearchResult, STTEvent, WordTimestamp
from app.persistence.database import get_persona, get_scenario
from app.providers.clickhouse.batch_writer import TelemetryBatcher
from app.providers.fakes.fake_providers import (
    FakeLLMStreamProvider,
    FakeSearchGroundingProvider,
    FakeSpeechProvider,
    generate_pcm_tone,
)
from app.voice.pacer import MonotonicAudioPacer
from app.voice.session import CallSession, VoiceTransport


class InMemoryVoiceTransport(VoiceTransport):
    """Test transport simulating Vonage WebSocket frames."""

    def __init__(self) -> None:
        self.inbound: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self.sent_audio_frames: list[bytes] = []
        self.sent_control_messages: list[dict[str, Any]] = []
        self.closed = False

    async def receive(self) -> dict[str, Any]:
        return await self.inbound.get()

    async def send_bytes(self, data: bytes) -> None:
        self.sent_audio_frames.append(data)

    async def send_text(self, data: str) -> None:
        self.sent_control_messages.append(json.loads(data))

    async def close(self, code: int = 1000) -> None:
        if not self.closed:
            self.closed = True
            await self.inbound.put({"type": "websocket.disconnect", "code": code})


async def test_pacer_frames_20ms_and_barge_in_clear_ack() -> None:
    sent_frames: list[bytes] = []
    controls: list[dict[str, str]] = []

    async def send_audio(frame: bytes) -> None:
        sent_frames.append(frame)

    async def send_ctrl(msg: dict[str, str]) -> None:
        controls.append(msg)

    # 16 kHz -> 640 bytes/frame
    pacer16 = MonotonicAudioPacer(16000, send_audio, send_ctrl)
    assert pacer16.frame_bytes == 640
    # 24 kHz -> 960 bytes/frame
    pacer24 = MonotonicAudioPacer(24000, send_audio, send_ctrl)
    assert pacer24.frame_bytes == 960

    pacer16.start()
    pcm = generate_pcm_tone(duration_ms=100.0, sample_rate=16000)
    wts = [
        WordTimestamp(word="Hallo", start_ms=0.0, end_ms=30.0),
        WordTimestamp(word="Welt", start_ms=35.0, end_ms=80.0),
        WordTimestamp(word="später", start_ms=90.0, end_ms=120.0),
    ]
    await pacer16.enqueue_pcm(pcm, word_timestamps=wts)
    await pacer16.mark_end_of_turn()
    await asyncio.sleep(0.05)

    await pacer16.barge_in()
    assert controls[-1] == {"action": "clear"}
    assert pacer16.is_clearing is True

    await asyncio.sleep(0.01)
    ack_ms = pacer16.on_websocket_cleared()
    assert ack_ms >= 5.0
    assert pacer16.is_clearing is False

    clipped = pacer16.get_spoken_prefix("Hallo Welt später", total_audio_ms=120.0)
    assert "Hallo" in clipped
    assert len(sent_frames) >= 1
    assert all(len(f) == 640 for f in sent_frames)
    await pacer16.stop()


async def test_warm_path_grounding_and_timeout_fallback(tmp_path: Path) -> None:
    class SlowSearch(SearchGroundingProvider):
        async def search(
            self, query: str, max_results: int = 3, search_depth: str = "basic"
        ) -> list[SearchResult]:
            await asyncio.sleep(0.4)
            return []

    bus = InMemoryRuntimeBus()
    speech = FakeSpeechProvider()
    telemetry = TelemetryBatcher(fallback_dir=str(tmp_path / "tel"))
    telemetry.start()

    # 1. Fast Tavily grounding stores 0ms greeting artifact in RuntimeBus.
    agent_fast = EscapeContextAgent(
        search_provider=FakeSearchGroundingProvider(),
        speech_provider=speech,
        runtime_bus=bus,
        telemetry=telemetry,
        grounding_timeout_seconds=2.8,
    )
    ctx_fast = await agent_fast.prepare_call_context(
        call_id="call-fast",
        user_hash="uh1234567890abcd",
        persona=get_persona("boss"),
        scenario=get_scenario("boring_meeting"),
        language=VoiceLanguage.DE,
        city="München",
    )
    assert ctx_fast.timed_out is False
    assert "München" in ctx_fast.alibi_text
    assert bus.get_greeting("call-fast") is not None

    # 2. Slow Tavily exceeding budget falls back gracefully without failing call setup.
    agent_timeout = EscapeContextAgent(
        search_provider=SlowSearch(),
        speech_provider=speech,
        runtime_bus=bus,
        telemetry=telemetry,
        grounding_timeout_seconds=0.05,
    )
    ctx_slow = await agent_timeout.prepare_call_context(
        call_id="call-slow",
        user_hash="uh1234567890abcd",
        persona=get_persona("mom"),
        scenario=get_scenario("bad_date"),
        language=VoiceLanguage.EN,
        city="Berlin",
    )
    assert ctx_slow.timed_out is True
    assert len(ctx_slow.alibi_text) > 10
    assert bus.get_greeting("call-slow") is not None
    await telemetry.close()


async def test_call_session_greeting_speculative_barge_in_and_end_call(tmp_path: Path) -> None:
    bus = InMemoryRuntimeBus()
    speech = FakeSpeechProvider()
    llm = FakeLLMStreamProvider()
    telemetry = TelemetryBatcher(fallback_dir=str(tmp_path / "tel_session"))
    telemetry.start()

    agent = EscapeContextAgent(
        search_provider=FakeSearchGroundingProvider(),
        speech_provider=speech,
        runtime_bus=bus,
        telemetry=telemetry,
    )
    persona = get_persona("boss")
    scenario = get_scenario("boring_meeting")
    await agent.prepare_call_context(
        call_id="call-live-1",
        user_hash="uh11112222333344",
        persona=persona,
        scenario=scenario,
        language=VoiceLanguage.DE,
        city="Berlin",
    )

    transport = InMemoryVoiceTransport()
    call_rec = CallRecord(
        id="call-live-1",
        user_id="u1",
        user_hash="uh11112222333344",
        phone_number_masked="+491***789",
        persona_id="boss",
        scenario_id="boring_meeting",
        language=VoiceLanguage.DE,
        city="Berlin",
    )
    session = CallSession(
        call=call_rec,
        persona=persona,
        scenario=scenario,
        speech_provider=speech,
        llm_provider=llm,
        telemetry=telemetry,
        runtime_bus=bus,
        transport=transport,
        store_transcripts=True,
        telemetry_enabled=True,
    )

    run_task = asyncio.create_task(session.run())
    await asyncio.sleep(0.06)

    # Pre-synthesized greeting should have started streaming immediately (0ms wait).
    assert len(transport.sent_audio_frames) >= 1
    assert speech.last_stt_stream is not None

    # Simulate caller barge-in while greeting is playing!
    await speech.last_stt_stream.push_event(
        STTEvent(kind="partial", text="Ja ich gehe", inactivity_prob=0.10)
    )
    await asyncio.sleep(0.02)
    assert {"action": "clear"} in transport.sent_control_messages

    # Simulate Vonage websocket:cleared ack.
    await transport.inbound.put({"type": "websocket.receive", "text": json.dumps({"event": "websocket:cleared"})})
    await asyncio.sleep(0.01)

    # Simulate speculative VAD >= 0.60 -> >= 0.88 + final transcript.
    await speech.last_stt_stream.push_event(STTEvent(kind="vad", inactivity_prob=0.65))
    await asyncio.sleep(0.02)
    await speech.last_stt_stream.push_event(STTEvent(kind="vad", inactivity_prob=0.91))
    await speech.last_stt_stream.push_event(STTEvent(kind="final", text="Ja ich gehe jetzt raus"))
    await asyncio.sleep(0.08)

    # Simulate second turn saying goodbye -> triggers Gemini `end_call` tool!
    await speech.last_stt_stream.push_event(
        STTEvent(kind="partial", text="Danke, tschüss!", inactivity_prob=0.1)
    )
    await speech.last_stt_stream.push_event(STTEvent(kind="vad", inactivity_prob=0.92))
    await speech.last_stt_stream.push_event(STTEvent(kind="final", text="Danke, tschüss!"))

    await asyncio.wait_for(run_task, timeout=3.0)

    assert call_rec.status == CallStatus.COMPLETED
    assert call_rec.end_reason == "llm_end_call"
    assert any(t.clipped_by_barge_in for t in session.transcript_turns)

    diag = LatencyDiagnosticianAgent(telemetry)
    report = await diag.diagnose(user_hash="uh11112222333344")
    assert report.sample_calls == 1
    assert report.sample_turns >= 1
    assert report.speculative_hit_rate > 0.0
    assert len(report.recommendations) >= 1

    await telemetry.close()


async def test_tts_prewarm_endpoint_telemetry_and_forced_closing_farewell(tmp_path: Path) -> None:
    from collections.abc import AsyncIterator
    from app.domain.ports import LLMStreamChunk, LLMStreamProvider, LLMUsageSnapshot

    class SilentEndCallLLM(LLMStreamProvider):
        """Mimics Gemini calling `end_call` with zero spoken text."""

        async def stream_reply(
            self,
            system_prompt: str,
            messages: list[dict[str, str]],
            model: str,
            thinking_budget: int = 0,
            enable_end_call_tool: bool = True,
        ) -> AsyncIterator[LLMStreamChunk]:
            yield LLMStreamChunk(
                tool_call_name="end_call",
                tool_call_args={"reason": "goodbye"},
            )
            yield LLMStreamChunk(
                is_final=True,
                usage=LLMUsageSnapshot(input_tokens=100, output_tokens=12),
            )

    bus = InMemoryRuntimeBus()
    speech = FakeSpeechProvider()
    llm = SilentEndCallLLM()
    tel_dir = tmp_path / "tel_opt"
    telemetry = TelemetryBatcher(fallback_dir=str(tel_dir))
    telemetry.start()

    persona = get_persona("mom")
    scenario = get_scenario("bad_date")
    transport = InMemoryVoiceTransport()
    call_rec = CallRecord(
        id="call-opt-1",
        user_id="u-opt",
        user_hash="uh99998888777766",
        phone_number_masked="+491***999",
        persona_id="mom",
        scenario_id="bad_date",
        language=VoiceLanguage.EN,
        city="Berlin",
    )
    session = CallSession(
        call=call_rec,
        persona=persona,
        scenario=scenario,
        speech_provider=speech,
        llm_provider=llm,
        telemetry=telemetry,
        runtime_bus=bus,
        transport=transport,
        store_transcripts=True,
        telemetry_enabled=True,
    )

    run_task = asyncio.create_task(session.run())
    await asyncio.sleep(0.05)
    assert speech.last_stt_stream is not None

    # User finishes speaking -> partial + speculative VAD (0.58 >= 0.55) pre-warms TTS WebSocket.
    await speech.last_stt_stream.push_event(
        STTEvent(kind="partial", text="Okay mom, see you soon, bye!", inactivity_prob=0.10)
    )
    await asyncio.sleep(0.025)
    await speech.last_stt_stream.push_event(STTEvent(kind="vad", inactivity_prob=0.58))
    await asyncio.sleep(0.025)
    assert len(speech.tts_streams) == 1  # Pre-warmed before commit!

    # Commit at 0.82 (>= 0.80 new threshold) reuses the pre-warmed TTS stream & speaks farewell.
    await speech.last_stt_stream.push_event(STTEvent(kind="vad", inactivity_prob=0.82))
    await speech.last_stt_stream.push_event(
        STTEvent(kind="final", text="Okay mom, see you soon, bye!")
    )

    await asyncio.wait_for(run_task, timeout=3.0)
    await telemetry.close()

    assert call_rec.status == CallStatus.COMPLETED
    assert call_rec.end_reason == "llm_end_call"
    # Pre-warmed stream was reused (no second TTS stream opened).
    assert len(speech.tts_streams) == 1
    assert speech.tts_streams[0].sent_texts == ["See you soon, I'm waiting!"]

    # Verify telemetry recorded endpoint_ms, tts_ws_connect (prewarmed=true), and non-zero farewell audio.
    turns = [json.loads(l) for l in (tel_dir / "turn_summary.jsonl").read_text().splitlines() if l.strip()]
    assert len(turns) == 1
    assert turns[0]["endpoint_ms"] > 0.0

    tts_rows = [json.loads(l) for l in (tel_dir / "tts_requests.jsonl").read_text().splitlines() if l.strip()]
    assert len(tts_rows) == 1
    assert tts_rows[0]["characters"] == len("See you soon, I'm waiting!")
    assert tts_rows[0]["audio_bytes"] > 0

    spans = [json.loads(l) for l in (tel_dir / "spans.jsonl").read_text().splitlines() if l.strip()]
    by_stage = {s["stage"]: s for s in spans}
    assert "endpoint" in by_stage and by_stage["endpoint"]["duration_ms"] > 0.0
    assert "tts_ws_connect" in by_stage
    assert '"prewarmed":true' in by_stage["tts_ws_connect"]["metadata_json"]

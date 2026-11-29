from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass, field
from enum import StrEnum

from app.domain.ports import LLMStreamChunk

logger = logging.getLogger("uvicorn.error")


class SpeculativeState(StrEnum):
    IDLE = "idle"
    SPECULATING = "speculating"
    COMMITTED = "committed"


def _token_similarity(a: str, b: str) -> float:
    words_a = set(a.lower().split())
    words_b = set(b.lower().split())
    if not words_a and not words_b:
        return 1.0
    if not words_a or not words_b:
        return 0.0
    return len(words_a & words_b) / len(words_a | words_b)


@dataclass(slots=True)
class SpeculativeDecision:
    """Summary returned when a turn commits or aborts."""

    state: SpeculativeState
    speculative_triggered: bool = False
    speculative_hit: bool = False
    speculative_aborted: bool = False
    speculative_saved_ms: float = 0.0
    transcript_used: str = ""


class SpeculativeTurnManager:
    """Two-stage Gradium Semantic VAD manager.

    - `inactivity_prob >= 0.60` with non-empty partial transcript -> launch speculative LLM stream
      into a token buffer without touching TTS yet.
    - `inactivity_prob < 0.40` while speculating -> caller resumed speaking; abort speculative task cleanly.
    - `inactivity_prob >= 0.88` while speculating -> commit buffered tokens directly to TTS and record
      `speculative_saved_ms`.
    """

    def __init__(
        self,
        llm_stream_factory: Callable[[str], AsyncIterator[LLMStreamChunk]],
        on_chunk: Callable[[LLMStreamChunk], Awaitable[None]],
        speculative_threshold: float = 0.60,
        commit_threshold: float = 0.88,
        abort_threshold: float = 0.40,
    ) -> None:
        self._llm_stream_factory = llm_stream_factory
        self._on_chunk = on_chunk
        self.speculative_threshold = speculative_threshold
        self.commit_threshold = commit_threshold
        self.abort_threshold = abort_threshold

        self.state: SpeculativeState = SpeculativeState.IDLE
        self.speculative_transcript: str = ""
        self.speculative_started_ns: int = 0
        self.speculative_saved_ms: float = 0.0
        self.speculative_triggered_count: int = 0
        self.speculative_hit_count: int = 0
        self.speculative_aborted_count: int = 0

        self._buffered_chunks: list[LLMStreamChunk] = []
        self._committed_event: asyncio.Event = asyncio.Event()
        self._task: asyncio.Task[None] | None = None
        self._lock: asyncio.Lock = asyncio.Lock()
        self._turn_completed_event: asyncio.Event = asyncio.Event()
        self._turn_completed_event.set()

    @property
    def buffered_count(self) -> int:
        return len(self._buffered_chunks)

    async def on_vad_probability(
        self, inactivity_prob: float, partial_transcript: str
    ) -> SpeculativeDecision:
        """React to Gradium 80ms Semantic VAD `inactivity_prob` updates."""
        async with self._lock:
            cleaned = partial_transcript.strip()

            if self.state == SpeculativeState.IDLE:
                if inactivity_prob >= self.speculative_threshold and cleaned:
                    self._start_speculative_locked(cleaned)
                    if inactivity_prob >= self.commit_threshold:
                        return await self._commit_locked(hit=True)
                    return SpeculativeDecision(
                        state=self.state,
                        speculative_triggered=True,
                        transcript_used=cleaned,
                    )
                return SpeculativeDecision(state=self.state)

            if self.state == SpeculativeState.SPECULATING:
                if inactivity_prob < self.abort_threshold:
                    await self._abort_locked()
                    return SpeculativeDecision(
                        state=self.state,
                        speculative_aborted=True,
                    )
                if inactivity_prob >= self.commit_threshold:
                    return await self._commit_locked(hit=True)
                return SpeculativeDecision(
                    state=self.state,
                    speculative_triggered=True,
                    transcript_used=self.speculative_transcript,
                )

            return SpeculativeDecision(state=self.state, transcript_used=self.speculative_transcript)

    async def on_final_transcript(self, final_transcript: str) -> SpeculativeDecision:
        """Commit speculative stream if aligned with final transcript, or start a fresh turn."""
        async with self._lock:
            cleaned = final_transcript.strip()
            if not cleaned:
                return SpeculativeDecision(state=self.state)

            if self.state == SpeculativeState.COMMITTED:
                return SpeculativeDecision(
                    state=self.state,
                    speculative_hit=self.speculative_saved_ms > 0,
                    speculative_saved_ms=self.speculative_saved_ms,
                    transcript_used=self.speculative_transcript,
                )

            if self.state == SpeculativeState.SPECULATING:
                if _token_similarity(self.speculative_transcript, cleaned) >= 0.65:
                    return await self._commit_locked(hit=True)
                # Final ASR diverged materially from speculative partial -> abort & restart cleanly.
                await self._abort_locked()

            # Launch committed turn directly from final transcript.
            self._start_speculative_locked(cleaned, count_as_speculative=False)
            return await self._commit_locked(hit=False)

    async def wait_turn_done(self) -> None:
        task = self._task
        if task is not None:
            await task

    async def reset_turn(self) -> None:
        async with self._lock:
            if self._task is not None and not self._task.done():
                self._task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await self._task
            self._task = None
            self._buffered_chunks.clear()
            self._committed_event.clear()
            self._turn_completed_event.set()
            self.state = SpeculativeState.IDLE
            self.speculative_transcript = ""
            self.speculative_started_ns = 0
            self.speculative_saved_ms = 0.0

    def _start_speculative_locked(
        self, transcript: str, count_as_speculative: bool = True
    ) -> None:
        self.state = SpeculativeState.SPECULATING
        self.speculative_transcript = transcript
        self.speculative_started_ns = time.monotonic_ns()
        self.speculative_saved_ms = 0.0
        self._buffered_chunks.clear()
        self._committed_event.clear()
        self._turn_completed_event.clear()
        if count_as_speculative:
            self.speculative_triggered_count += 1
        self._task = asyncio.create_task(self._consume_llm(transcript))

    async def _abort_locked(self) -> None:
        if self._task is not None and not self._task.done():
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
        self._task = None
        self._buffered_chunks.clear()
        self._committed_event.clear()
        self._turn_completed_event.set()
        self.speculative_aborted_count += 1
        self.state = SpeculativeState.IDLE
        self.speculative_transcript = ""
        self.speculative_started_ns = 0
        self.speculative_saved_ms = 0.0

    async def _commit_locked(self, hit: bool) -> SpeculativeDecision:
        self.state = SpeculativeState.COMMITTED
        now_ns = time.monotonic_ns()
        saved_ms = 0.0
        if hit and self.speculative_started_ns > 0:
            saved_ms = round(max(0.0, (now_ns - self.speculative_started_ns) / 1_000_000.0), 3)
            self.speculative_hit_count += 1
        self.speculative_saved_ms = saved_ms
        self._committed_event.set()
        return SpeculativeDecision(
            state=self.state,
            speculative_triggered=hit,
            speculative_hit=hit,
            speculative_saved_ms=saved_ms,
            transcript_used=self.speculative_transcript,
        )

    async def _consume_llm(self, transcript: str) -> None:
        emitted_final = False
        try:
            async for chunk in self._llm_stream_factory(transcript):
                if self._committed_event.is_set():
                    await self._flush_buffer()
                    await self._on_chunk(chunk)
                    if chunk.is_final:
                        emitted_final = True
                else:
                    self._buffered_chunks.append(chunk)

            # Wait for commit if LLM finished before VAD commit threshold was reached.
            if not self._committed_event.is_set():
                await self._committed_event.wait()
            if await self._flush_buffer():
                emitted_final = True
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.error("LLM stream failed during turn: %s", exc)
            if not self._committed_event.is_set():
                await self._committed_event.wait()
            if await self._flush_buffer():
                emitted_final = True
        finally:
            if self._committed_event.is_set() and not emitted_final:
                with contextlib.suppress(Exception):
                    await self._on_chunk(LLMStreamChunk(is_final=True))
            self._turn_completed_event.set()

    async def _flush_buffer(self) -> bool:
        if not self._buffered_chunks:
            return False
        pending = list(self._buffered_chunks)
        self._buffered_chunks.clear()
        saw_final = False
        for chunk in pending:
            if chunk.is_final:
                saw_final = True
            await self._on_chunk(chunk)
        return saw_final

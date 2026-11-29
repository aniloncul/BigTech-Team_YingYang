from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from app.domain.ports import WordTimestamp


@dataclass(slots=True)
class _QueuedAudioItem:
    pcm_bytes: bytes
    word_timestamps: list[WordTimestamp] = field(default_factory=list)
    is_end_of_turn: bool = False


class MonotonicAudioPacer:
    """Drives 20 ms L16 mono PCM frames with monotonic pacing and Vonage barge-in clearing.

    - 16 kHz L16 mono -> 640 bytes / 20 ms frame
    - 24 kHz L16 mono -> 960 bytes / 20 ms frame
    """

    FRAME_DURATION_MS: float = 20.0
    FRAME_DURATION_NS: int = 20_000_000

    def __init__(
        self,
        sample_rate: int,
        send_audio: Callable[[bytes], Awaitable[None]],
        send_control: Callable[[dict[str, str]], Awaitable[None]],
    ) -> None:
        self.sample_rate = sample_rate
        self.frame_bytes = int(sample_rate * 2 * (self.FRAME_DURATION_MS / 1000.0))
        self._send_audio = send_audio
        self._send_control = send_control

        self._queue: asyncio.Queue[_QueuedAudioItem] = asyncio.Queue()
        self._pcm_buffer = bytearray()
        self._word_timestamps: list[WordTimestamp] = []
        self._turn_done_event = asyncio.Event()
        self._turn_done_event.set()

        self.played_ms: float = 0.0
        self.frames_sent: int = 0
        self.is_speaking: bool = False
        self.is_clearing: bool = False
        self._barge_in_requested_ns: int = 0
        self.last_barge_in_clear_ack_ms: float = 0.0
        self._closed: bool = False
        self._task: asyncio.Task[None] | None = None

    def start(self) -> None:
        if self._task is None or self._task.done():
            self._closed = False
            self._task = asyncio.create_task(self._run_loop())

    async def stop(self) -> None:
        self._closed = True
        if self._task is not None and not self._task.done():
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
        self._task = None

    def reset_turn_tracking(self) -> None:
        self.played_ms = 0.0
        self._word_timestamps.clear()

    async def enqueue_pcm(
        self,
        pcm_bytes: bytes,
        word_timestamps: list[WordTimestamp] | None = None,
    ) -> None:
        if self._closed or not pcm_bytes:
            return
        self._turn_done_event.clear()
        self.is_speaking = True
        await self._queue.put(
            _QueuedAudioItem(
                pcm_bytes=pcm_bytes,
                word_timestamps=list(word_timestamps or []),
            )
        )

    async def mark_end_of_turn(self) -> None:
        if self._closed:
            return
        await self._queue.put(_QueuedAudioItem(pcm_bytes=b"", is_end_of_turn=True))

    async def wait_until_drained(self) -> None:
        await self._turn_done_event.wait()

    async def barge_in(self) -> None:
        """Immediately flush queued audio and emit Vonage `{"action": "clear"}`."""
        self._drain_queue_nowait()
        self._pcm_buffer.clear()
        self.is_speaking = False
        self.is_clearing = True
        self._barge_in_requested_ns = time.monotonic_ns()
        self._turn_done_event.set()
        await self._send_control({"action": "clear"})

    def on_websocket_cleared(self) -> float:
        """Record latency between `{"action": "clear"}` and Vonage `websocket:cleared` ack."""
        self.is_clearing = False
        if self._barge_in_requested_ns <= 0:
            return 0.0
        ack_ms = round(
            max(0.0, (time.monotonic_ns() - self._barge_in_requested_ns) / 1_000_000.0), 3
        )
        self._barge_in_requested_ns = 0
        self.last_barge_in_clear_ack_ms = ack_ms
        return ack_ms

    def get_spoken_prefix(self, full_text: str, total_audio_ms: float = 0.0) -> str:
        """Clip assistant transcript to the words actually played before barge-in."""
        text = full_text.strip()
        if not text:
            return ""
        if self.played_ms <= 0.0:
            return ""

        if self._word_timestamps:
            spoken = [wt.word for wt in self._word_timestamps if wt.start_ms < self.played_ms]
            if spoken:
                return " ".join(spoken).strip()
            return ""

        # Proportional fallback when provider does not supply word timestamps.
        if total_audio_ms > 0.0:
            ratio = min(1.0, max(0.0, self.played_ms / total_audio_ms))
            words = text.split()
            keep = max(1, int(round(len(words) * ratio))) if ratio > 0 else 0
            return " ".join(words[:keep]).strip()
        return text

    def _drain_queue_nowait(self) -> None:
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
            except asyncio.QueueEmpty:
                break

    async def _run_loop(self) -> None:
        next_deadline_ns: int | None = None

        while not self._closed:
            item = await self._queue.get()

            if item.word_timestamps:
                self._word_timestamps.extend(item.word_timestamps)

            if item.pcm_bytes:
                self._pcm_buffer.extend(item.pcm_bytes)

            while len(self._pcm_buffer) >= self.frame_bytes and not self.is_clearing:
                frame = bytes(self._pcm_buffer[: self.frame_bytes])
                del self._pcm_buffer[: self.frame_bytes]
                next_deadline_ns = await self._pace_and_send(frame, next_deadline_ns)

            if item.is_end_of_turn:
                if len(self._pcm_buffer) > 0 and not self.is_clearing:
                    padded = bytes(self._pcm_buffer) + bytes(
                        self.frame_bytes - len(self._pcm_buffer)
                    )
                    self._pcm_buffer.clear()
                    next_deadline_ns = await self._pace_and_send(padded, next_deadline_ns)
                if self._queue.empty():
                    self.is_speaking = False
                    next_deadline_ns = None
                    self._turn_done_event.set()

    async def _pace_and_send(
        self, frame: bytes, next_deadline_ns: int | None
    ) -> int:
        now_ns = time.monotonic_ns()
        if next_deadline_ns is None:
            next_deadline_ns = now_ns
        else:
            sleep_ns = next_deadline_ns - now_ns
            if sleep_ns > 0:
                await asyncio.sleep(sleep_ns / 1_000_000_000.0)

        if not self.is_clearing:
            await self._send_audio(frame)
            self.frames_sent += 1
            self.played_ms += self.FRAME_DURATION_MS

        return next_deadline_ns + self.FRAME_DURATION_NS

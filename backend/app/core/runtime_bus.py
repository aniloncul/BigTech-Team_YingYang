from __future__ import annotations

import asyncio
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any


@dataclass(slots=True)
class GreetingArtifact:
    """Pre-synthesized opening greeting PCM cached during the warm grounding phase."""

    pcm_bytes: bytes
    sample_rate: int
    greeting_text: str
    alibi_context: str
    created_monotonic: float = field(default_factory=time.monotonic)
    ttl_seconds: float = 120.0

    def is_expired(self, now_monotonic: float | None = None) -> bool:
        now = time.monotonic() if now_monotonic is None else now_monotonic
        return (now - self.created_monotonic) > self.ttl_seconds


class InMemoryRuntimeBus:
    """Process-local coordination hub: locks, rate limits, SSE pub/sub, and greeting PCM store."""

    def __init__(self) -> None:
        self._call_locks: dict[str, asyncio.Lock] = {}
        self._rate_windows: dict[str, deque[float]] = defaultdict(deque)
        self._subscribers: dict[str, set[asyncio.Queue[dict[str, Any]]]] = defaultdict(set)
        self._greetings: dict[str, GreetingArtifact] = {}
        self._active_sessions: dict[str, Any] = {}

    def get_call_lock(self, call_id: str) -> asyncio.Lock:
        lock = self._call_locks.get(call_id)
        if lock is None:
            lock = asyncio.Lock()
            self._call_locks[call_id] = lock
        return lock

    def check_rate_limit(self, key: str, max_requests: int, window_seconds: int) -> bool:
        """Return True if request is within sliding window quota, False if rate-limited."""
        now = time.monotonic()
        bucket = self._rate_windows[key]
        cutoff = now - window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= max_requests:
            return False
        bucket.append(now)
        return True

    def subscribe(self, call_id: str) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=128)
        self._subscribers[call_id].add(queue)
        return queue

    def unsubscribe(self, call_id: str, queue: asyncio.Queue[dict[str, Any]]) -> None:
        subs = self._subscribers.get(call_id)
        if subs:
            subs.discard(queue)
            if not subs:
                self._subscribers.pop(call_id, None)

    def publish_event(self, call_id: str, event_type: str, data: dict[str, Any]) -> None:
        """Broadcast an SSE event to all active call subscribers without blocking."""
        payload = {
            "event": event_type,
            "timestamp": datetime.now(UTC).isoformat(),
            "data": data,
        }
        for queue in list(self._subscribers.get(call_id, ())):
            try:
                queue.put_nowait(payload)
            except asyncio.QueueFull:
                # Drop oldest item so fast updates are never stalled by a slow SSE reader.
                try:
                    queue.get_nowait()
                    queue.put_nowait(payload)
                except asyncio.QueueEmpty:
                    pass

    def store_greeting(self, call_id: str, artifact: GreetingArtifact) -> None:
        self._evict_expired_greetings()
        self._greetings[call_id] = artifact

    def get_greeting(self, call_id: str) -> GreetingArtifact | None:
        artifact = self._greetings.get(call_id)
        if artifact is None:
            return None
        if artifact.is_expired():
            self._greetings.pop(call_id, None)
            return None
        return artifact

    def pop_greeting(self, call_id: str) -> GreetingArtifact | None:
        artifact = self._greetings.pop(call_id, None)
        if artifact is None or artifact.is_expired():
            return None
        return artifact

    def _evict_expired_greetings(self) -> None:
        now = time.monotonic()
        expired = [cid for cid, art in self._greetings.items() if art.is_expired(now)]
        for cid in expired:
            self._greetings.pop(cid, None)

    def register_active_session(self, call_id: str, session: Any) -> None:
        self._active_sessions[call_id] = session

    def get_active_session(self, call_id: str) -> Any | None:
        return self._active_sessions.get(call_id)

    def unregister_active_session(self, call_id: str) -> None:
        self._active_sessions.pop(call_id, None)

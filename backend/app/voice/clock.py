from __future__ import annotations

import time
from dataclasses import dataclass, field

from app.domain.entities import StageSpan


@dataclass(slots=True)
class TurnClock:
    """High-resolution monotonic clock tracking microsecond/millisecond pipeline spans."""

    call_id: str
    turn_id: str
    user_hash: str
    origin_ns: int = field(default_factory=time.monotonic_ns)
    marks_ns: dict[str, int] = field(default_factory=dict)
    spans: list[StageSpan] = field(default_factory=list)
    _open_spans: dict[str, tuple[int, str]] = field(default_factory=dict)

    def mark(self, name: str) -> int:
        now = time.monotonic_ns()
        self.marks_ns[name] = now
        return now

    def since_origin_ms(self, ts_ns: int | None = None) -> float:
        target = time.monotonic_ns() if ts_ns is None else ts_ns
        return round((target - self.origin_ns) / 1_000_000.0, 3)

    def elapsed_ms(self, start_mark: str, end_mark: str | None = None) -> float:
        start = self.marks_ns.get(start_mark)
        if start is None:
            return 0.0
        end = time.monotonic_ns() if end_mark is None else self.marks_ns.get(end_mark)
        if end is None:
            return 0.0
        return round(max(0.0, (end - start) / 1_000_000.0), 3)

    def start_span(self, stage: str, provider: str = "") -> None:
        self._open_spans[stage] = (time.monotonic_ns(), provider)

    def end_span(self, stage: str, status: str = "ok", metadata_json: str = "{}") -> StageSpan | None:
        entry = self._open_spans.pop(stage, None)
        if entry is None:
            return None
        start_ns, provider = entry
        end_ns = time.monotonic_ns()
        span = StageSpan(
            call_id=self.call_id,
            turn_id=self.turn_id,
            user_hash=self.user_hash,
            stage=stage,
            start_ms=self.since_origin_ms(start_ns),
            end_ms=self.since_origin_ms(end_ns),
            duration_ms=round(max(0.0, (end_ns - start_ns) / 1_000_000.0), 3),
            provider=provider,
            status=status,
            metadata_json=metadata_json,
        )
        self.spans.append(span)
        return span

    def record_span(
        self,
        stage: str,
        duration_ms: float,
        provider: str = "",
        status: str = "ok",
        metadata_json: str = "{}",
    ) -> StageSpan:
        end_ms = self.since_origin_ms()
        start_ms = max(0.0, round(end_ms - duration_ms, 3))
        span = StageSpan(
            call_id=self.call_id,
            turn_id=self.turn_id,
            user_hash=self.user_hash,
            stage=stage,
            start_ms=start_ms,
            end_ms=end_ms,
            duration_ms=round(max(0.0, duration_ms), 3),
            provider=provider,
            status=status,
            metadata_json=metadata_json,
        )
        self.spans.append(span)
        return span

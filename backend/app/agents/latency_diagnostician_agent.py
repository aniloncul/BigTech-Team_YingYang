from __future__ import annotations

import math
from dataclasses import asdict, dataclass

from app.domain.ports import TelemetrySink


@dataclass(slots=True)
class StageLatencySummary:
    stage: str
    count: int
    p50_ms: float
    p95_ms: float
    mean_ms: float


@dataclass(slots=True)
class LatencyInsightsReport:
    sample_turns: int
    sample_calls: int
    dominant_bottleneck: str
    speculative_hit_rate: float
    avg_speculative_saved_ms: float
    barge_in_clear_ack_p95_ms: float
    total_turn_p50_ms: float
    total_turn_p95_ms: float
    stages: list[StageLatencySummary]
    recommendations: list[str]

    def to_dict(self) -> dict[str, object]:
        return {
            "sample_turns": self.sample_turns,
            "sample_calls": self.sample_calls,
            "dominant_bottleneck": self.dominant_bottleneck,
            "speculative_hit_rate": self.speculative_hit_rate,
            "avg_speculative_saved_ms": self.avg_speculative_saved_ms,
            "barge_in_clear_ack_p95_ms": self.barge_in_clear_ack_p95_ms,
            "total_turn_p50_ms": self.total_turn_p50_ms,
            "total_turn_p95_ms": self.total_turn_p95_ms,
            "stages": [asdict(s) for s in self.stages],
            "recommendations": self.recommendations,
        }


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(ordered[0], 3)
    rank = (pct / 100.0) * (len(ordered) - 1)
    lo = int(math.floor(rank))
    hi = int(math.ceil(rank))
    if lo == hi:
        return round(ordered[lo], 3)
    frac = rank - lo
    return round(ordered[lo] * (1.0 - frac) + ordered[hi] * frac, 3)


def _mean(values: list[float]) -> float:
    if not values:
        return 0.0
    return round(sum(values) / len(values), 3)


class LatencyDiagnosticianAgent:
    """Cold-path analytics agent summarizing pipeline bottlenecks and speculative VAD efficiency."""

    STAGE_FIELDS: tuple[tuple[str, str], ...] = (
        ("endpoint", "endpoint_ms"),
        ("stt", "stt_ms"),
        ("llm_ttft", "llm_ttft_ms"),
        ("thinking", "thinking_ms"),
        ("tts_ttfb", "tts_ttfb_ms"),
    )

    def __init__(self, telemetry: TelemetrySink) -> None:
        self.telemetry = telemetry

    async def diagnose(
        self, user_hash: str | None = None, limit: int = 200
    ) -> LatencyInsightsReport:
        metrics = await self.telemetry.query_recent_metrics(user_hash=user_hash, limit=limit)
        turns = metrics.get("turn_summary", [])
        calls = metrics.get("call_summary", [])

        stage_summaries: list[StageLatencySummary] = []
        for stage_name, field_name in self.STAGE_FIELDS:
            vals = [float(row.get(field_name, 0.0) or 0.0) for row in turns]
            non_zero = [v for v in vals if v > 0.0]
            series = non_zero if non_zero else vals
            stage_summaries.append(
                StageLatencySummary(
                    stage=stage_name,
                    count=len(series),
                    p50_ms=_percentile(series, 50.0),
                    p95_ms=_percentile(series, 95.0),
                    mean_ms=_mean(series),
                )
            )

        total_vals = [float(row.get("total_turn_ms", 0.0) or 0.0) for row in turns]
        triggered = [row for row in turns if bool(row.get("speculative_triggered"))]
        hits = [row for row in triggered if bool(row.get("speculative_hit"))]
        saved_vals = [float(row.get("speculative_saved_ms", 0.0) or 0.0) for row in hits]
        barge_acks = [
            float(row.get("barge_in_clear_ack_ms", 0.0) or 0.0)
            for row in turns
            if bool(row.get("barge_in_occurred"))
        ]

        hit_rate = round(len(hits) / len(triggered), 3) if triggered else 0.0
        avg_saved = _mean(saved_vals)
        barge_p95 = _percentile(barge_acks, 95.0)

        dominant = "none"
        if stage_summaries:
            top_stage = max(stage_summaries, key=lambda s: s.p95_ms)
            if top_stage.p95_ms > 0.0:
                dominant = top_stage.stage

        recommendations = self._build_recommendations(
            stage_summaries=stage_summaries,
            dominant=dominant,
            hit_rate=hit_rate,
            triggered_count=len(triggered),
            barge_p95=barge_p95,
            sample_turns=len(turns),
        )

        return LatencyInsightsReport(
            sample_turns=len(turns),
            sample_calls=len(calls),
            dominant_bottleneck=dominant,
            speculative_hit_rate=hit_rate,
            avg_speculative_saved_ms=avg_saved,
            barge_in_clear_ack_p95_ms=barge_p95,
            total_turn_p50_ms=_percentile(total_vals, 50.0),
            total_turn_p95_ms=_percentile(total_vals, 95.0),
            stages=stage_summaries,
            recommendations=recommendations,
        )

    def _build_recommendations(
        self,
        *,
        stage_summaries: list[StageLatencySummary],
        dominant: str,
        hit_rate: float,
        triggered_count: int,
        barge_p95: float,
        sample_turns: int,
    ) -> list[str]:
        if sample_turns == 0:
            return ["Place at least one test escape call to collect turn latency telemetry."]

        recs: list[str] = []
        by_stage = {s.stage: s for s in stage_summaries}

        if dominant == "thinking" and by_stage["thinking"].p95_ms > 50.0:
            recs.append(
                "Set GEMINI_THINKING_BUDGET=0 on the hot path to eliminate reasoning token overhead."
            )
        elif dominant == "llm_ttft" and by_stage["llm_ttft"].p95_ms > 300.0:
            recs.append(
                "Keep system prompts compact and use gemini-2.5-flash-lite with early speculative VAD."
            )
        elif dominant == "tts_ttfb" and by_stage["tts_ttfb"].p95_ms > 250.0:
            recs.append(
                "Verify Gradium EU WebSocket proximity and trigger TTS flush on the first 5-7 words."
            )
        elif dominant == "endpoint" and by_stage["endpoint"].p95_ms > 400.0:
            recs.append(
                "Lower speculative_vad_threshold slightly (e.g. 0.55) to overlap endpointing with LLM TTFT."
            )
        elif dominant == "stt" and by_stage["stt"].p95_ms > 200.0:
            recs.append("Check 20ms PCM framing cadence toward Gradium EU ASR.")

        if triggered_count >= 3 and hit_rate < 0.6:
            recs.append(
                "Speculative hit rate is below 60%; raise speculative_vad_threshold from 0.60 to 0.68 to curb false starts."
            )
        if barge_p95 > 120.0:
            recs.append(
                "Vonage websocket:cleared ack p95 exceeds 120ms; verify EU media region pinning."
            )
        if not recs:
            recs.append("Voice pipeline stages are well balanced within real-time latency budgets.")
        return recs

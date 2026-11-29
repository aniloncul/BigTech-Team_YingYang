import Foundation

struct LatencyStageRow: Identifiable, Equatable {
    let id: String
    let label: String
    let valueText: String
    let detail: String
    let tone: DSStatusTone

    static func rows(from summary: StageLatencySummary) -> [LatencyStageRow] {
        var items: [LatencyStageRow] = [
            LatencyStageRow(
                id: "vad",
                label: "Semantic VAD",
                valueText: "\(Int(summary.semanticVadMs)) ms",
                detail: "Gradium EU 80 ms step endpointing",
                tone: .active
            ),
            LatencyStageRow(
                id: "llm_ttft",
                label: "Speculative LLM TTFT",
                valueText: "\(Int(summary.speculativeLlmTtftMs)) ms",
                detail: "Saved \(Int(summary.speculativeSavedMs)) ms via pre-warm",
                tone: .success
            ),
            LatencyStageRow(
                id: "thinking",
                label: "Thinking Tokens / ms",
                valueText: "\(summary.thinkingTokens) tok · \(Int(summary.thinkingMs)) ms",
                detail: "Gemini 2.5 Flash-Lite (thinking_budget=0)",
                tone: .neutral
            ),
            LatencyStageRow(
                id: "chunker",
                label: "Adaptive Chunker",
                valueText: "\(Int(summary.chunkerMs)) ms",
                detail: "First 5–7 word flush boundary",
                tone: .neutral
            ),
            LatencyStageRow(
                id: "tts_ttfb",
                label: "Gradium TTS TTFB",
                valueText: "\(Int(summary.gradiumTtsTtfbMs)) ms",
                detail: "Zero-Resample 16-bit LE Mono PCM",
                tone: .success
            ),
            LatencyStageRow(
                id: "v2v_total",
                label: "Voice-to-Voice Total",
                valueText: "p50 \(Int(summary.voiceToVoiceP50Ms)) ms · p95 \(Int(summary.voiceToVoiceP95Ms)) ms",
                detail: "Gateway end-to-end target ≤ 550 ms p50",
                tone: summary.voiceToVoiceP50Ms <= 550 ? .success : .warning
            )
        ]

        if let bargeInMs = summary.bargeInClearAckMs {
            items.append(
                LatencyStageRow(
                    id: "barge_in",
                    label: "Vonage Barge-In Clear Ack",
                    valueText: "\(Int(bargeInMs)) ms",
                    detail: "websocket:cleared buffer flush",
                    tone: .active
                )
            )
        }
        return items
    }
}

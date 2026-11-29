import Foundation

struct CallTimelineStep: Identifiable, Equatable {
    let status: CallStatus
    let title: String
    let subtitle: String
    let isCompleted: Bool
    let isCurrent: Bool

    var id: String { status.rawValue }

    static let orderedPipeline: [(CallStatus, String, String)] = [
        (.scheduled, "Scheduled", "EU Frankfurt gateway & runtime bus initialized"),
        (.grounding, "Tavily Ringing-Window Grounding", "Fetching local German transit & context (0 ms hot-path)"),
        (.dialing, "Dialing +49 PSTN", "Vonage EU Voice API placing outbound call"),
        (.ringing, "Ringing & Gradium Pre-warm", "Opening PCM 16 kHz audio pre-synthesized"),
        (.connected, "Connected", "80 ms Semantic VAD & Speculative Gemini streaming"),
        (.completed, "Completed", "ClickHouse stage telemetry finalized")
    ]
}

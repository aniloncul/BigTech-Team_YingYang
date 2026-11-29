import Foundation

nonisolated enum CallStatus: String, CaseIterable, Codable, Sendable {
    case scheduled
    case grounding
    case dialing
    case ringing
    case connected
    case completed
    case cancelled
    case failed

    var isActive: Bool {
        switch self {
        case .scheduled, .grounding, .dialing, .ringing, .connected:
            true
        case .completed, .cancelled, .failed:
            false
        }
    }

    var isCancellable: Bool {
        switch self {
        case .scheduled, .grounding, .dialing, .ringing:
            true
        case .connected, .completed, .cancelled, .failed:
            false
        }
    }

    var displayTitle: String {
        switch self {
        case .scheduled: "Scheduled"
        case .grounding: "Tavily Grounding"
        case .dialing: "Dialing +49"
        case .ringing: "Ringing"
        case .connected: "Connected"
        case .completed: "Completed"
        case .cancelled: "Cancelled"
        case .failed: "Failed"
        }
    }
}

nonisolated struct GroundedAlibi: Equatable, Codable, Sendable {
    let headline: String
    let summary: String
    let sourceLabel: String
    let city: String?
    let generatedAt: Date
}

nonisolated struct StageLatencySummary: Equatable, Codable, Sendable {
    let semanticVadMs: Double
    let speculativeLlmTtftMs: Double
    let thinkingTokens: Int
    let thinkingMs: Double
    let chunkerMs: Double
    let gradiumTtsTtfbMs: Double
    let voiceToVoiceP50Ms: Double
    let voiceToVoiceP95Ms: Double
    let speculativeSavedMs: Double
    let bargeInClearAckMs: Double?
}

nonisolated enum SpeakerRole: String, Codable, Sendable {
    case agent
    case user

    var displayName: String {
        switch self {
        case .agent: "Lifeline Agent"
        case .user: "You"
        }
    }
}

nonisolated struct TranscriptTurn: Identifiable, Equatable, Codable, Sendable {
    let id: String
    let speaker: SpeakerRole
    let text: String
    let timestampOffsetMs: Int
    let interrupted: Bool
    let playedRatio: Double
}

nonisolated struct EscapeCall: Identifiable, Equatable, Codable, Sendable {
    let id: String
    let personaId: String
    let personaName: String
    let scenarioId: String
    let scenarioTitle: String
    let language: VoiceLanguage
    let targetPhoneE164: String
    let delaySeconds: Int
    let city: String?
    let contextNote: String?
    let status: CallStatus
    let alibi: GroundedAlibi?
    let latency: StageLatencySummary?
    let transcriptTurns: [TranscriptTurn]
    let transcriptStored: Bool
    let createdAt: Date
    let endedAt: Date?
    let durationSeconds: Int?
}

nonisolated struct CallStreamEvent: Identifiable, Equatable, Codable, Sendable {
    let id: String
    let callId: String
    let status: CallStatus
    let message: String
    let alibi: GroundedAlibi?
    let latency: StageLatencySummary?
    let transcriptTurn: TranscriptTurn?
    let timestamp: Date
}

nonisolated struct EscapeCallConfiguration: Equatable, Sendable {
    let scenarioId: String
    let personaId: String
    let language: VoiceLanguage
    let delaySeconds: Int
    let city: String?
    let contextNote: String?
}

nonisolated struct LatencyInsights: Equatable, Codable, Sendable {
    let totalCallsAnalyzed: Int
    let overallP50Ms: Double
    let overallP95Ms: Double
    let speculativeHitRate: Double
    let topBottleneckStage: String
    let recommendation: String
}

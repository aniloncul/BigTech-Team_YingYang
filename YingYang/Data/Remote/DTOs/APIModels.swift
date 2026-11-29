import Foundation

nonisolated struct HealthzResponseDTO: Codable, Sendable {
    let status: String
    let env: String?
    let mode: String?
    let providers: [String: String]?
}

nonisolated struct GoogleAuthRequestDTO: Codable, Sendable {
    let idToken: String?
    let authorizationCode: String?
    let codeVerifier: String?
    let redirectURI: String?

    enum CodingKeys: String, CodingKey {
        case idToken = "id_token"
        case authorizationCode = "authorization_code"
        case codeVerifier = "code_verifier"
        case redirectURI = "redirect_uri"
    }
}

nonisolated struct DevAuthRequestDTO: Codable, Sendable {
    let email: String?
    let displayName: String?

    init(email: String?, name: String?) {
        self.email = email
        self.displayName = name
    }

    enum CodingKeys: String, CodingKey {
        case email
        case displayName = "display_name"
    }
}

nonisolated struct RefreshTokenRequestDTO: Codable, Sendable {
    let refreshToken: String

    enum CodingKeys: String, CodingKey {
        case refreshToken = "refresh_token"
    }
}

nonisolated struct UserDTO: Codable, Sendable {
    let id: String
    let email: String
    let displayName: String
    let verifiedPhone: String?
    let callerFromNumber: String?
    let defaultLanguage: String?
    let transcriptStorageConsent: Bool?
    let createdAt: Date?

    enum CodingKeys: String, CodingKey {
        case id
        case email
        case displayName = "display_name"
        case verifiedPhone = "verified_phone"
        case callerFromNumber = "caller_from_number"
        case defaultLanguage = "default_language"
        case transcriptStorageConsent = "transcript_storage_consent"
        case createdAt = "created_at"
    }
}

nonisolated struct AuthResponseDTO: Codable, Sendable {
    let accessToken: String
    let refreshToken: String
    let user: UserDTO

    enum CodingKeys: String, CodingKey {
        case accessToken = "access_token"
        case refreshToken = "refresh_token"
        case user
    }
}

nonisolated struct PhoneVerifyStartRequestDTO: Codable, Sendable {
    let e164: String

    enum CodingKeys: String, CodingKey {
        case e164 = "phone_number"
    }
}

nonisolated struct PhoneVerifyStartDTO: Codable, Sendable {
    let requestId: String
    let e164: String?
    let phoneMasked: String?
    let expiresInSeconds: Int?

    enum CodingKeys: String, CodingKey {
        case requestId = "request_id"
        case e164
        case phoneMasked = "phone_masked"
        case expiresInSeconds = "expires_in_seconds"
    }
}

nonisolated struct PhoneVerifyCheckRequestDTO: Codable, Sendable {
    let requestId: String
    let code: String

    enum CodingKeys: String, CodingKey {
        case requestId = "request_id"
        case code
    }
}

nonisolated struct PhoneVerifyCheckDTO: Codable, Sendable {
    let verified: Bool
    let user: UserDTO?
    let phoneMasked: String?
    let status: String?

    enum CodingKeys: String, CodingKey {
        case verified
        case user
        case phoneMasked = "phone_masked"
        case status
    }
}

nonisolated struct PersonaDTO: Codable, Sendable {
    let id: String
    let slug: String?
    let displayName: String?
    let name: String?
    let roleLabel: [String: String]?
    let roleTitle: String?
    let descriptions: [String: String]?
    let description: String?
    let traits: [String]?
    let supportedLanguages: [String]?
    let sampleScripts: [String: String]?
    let voiceIds: [String: String]?
    let voiceProfileId: String?
    let defaultTone: String?

    enum CodingKeys: String, CodingKey {
        case id
        case slug
        case displayName = "display_name"
        case name
        case roleLabel = "role_label"
        case roleTitle = "role_title"
        case descriptions
        case description
        case traits
        case supportedLanguages = "supported_languages"
        case sampleScripts = "sample_scripts"
        case voiceIds = "voice_ids"
        case voiceProfileId = "voice_profile_id"
        case defaultTone = "default_tone"
    }
}

nonisolated struct ScenarioDTO: Codable, Sendable {
    let id: String
    let slug: String?
    let title: String?
    let titles: [String: String]?
    let subtitle: String?
    let defaultContextHint: String?
    let defaultAlibiPrompts: [String: String]?
    let urgencyBadge: String?
    let urgencyLevel: String?
    let recommendedPersonaId: String?

    enum CodingKeys: String, CodingKey {
        case id
        case slug
        case title
        case titles
        case subtitle
        case defaultContextHint = "default_context_hint"
        case defaultAlibiPrompts = "default_alibi_prompts"
        case urgencyBadge = "urgency_badge"
        case urgencyLevel = "urgency_level"
        case recommendedPersonaId = "recommended_persona_id"
    }
}

nonisolated struct CreateEscapeCallRequestDTO: Codable, Sendable {
    let personaId: String
    let scenarioId: String
    let language: String
    let delaySeconds: Int
    let city: String?
    let context: String?

    enum CodingKeys: String, CodingKey {
        case personaId = "persona_id"
        case scenarioId = "scenario_id"
        case language
        case delaySeconds = "delay_seconds"
        case city
        case context = "custom_context"
    }
}

nonisolated struct GroundedAlibiDTO: Codable, Sendable {
    let headline: String
    let summary: String
    let sourceLabel: String
    let city: String?
    let generatedAt: Date

    enum CodingKeys: String, CodingKey {
        case headline
        case summary
        case sourceLabel = "source_label"
        case city
        case generatedAt = "generated_at"
    }
}

nonisolated struct LatencySummaryDTO: Codable, Sendable {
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

    enum CodingKeys: String, CodingKey {
        case semanticVadMs = "semantic_vad_ms"
        case speculativeLlmTtftMs = "speculative_llm_ttft_ms"
        case thinkingTokens = "thinking_tokens"
        case thinkingMs = "thinking_ms"
        case chunkerMs = "chunker_ms"
        case gradiumTtsTtfbMs = "gradium_tts_ttfb_ms"
        case voiceToVoiceP50Ms = "voice_to_voice_p50_ms"
        case voiceToVoiceP95Ms = "voice_to_voice_p95_ms"
        case speculativeSavedMs = "speculative_saved_ms"
        case bargeInClearAckMs = "barge_in_clear_ack_ms"
    }
}

nonisolated struct CallDTO: Codable, Sendable {
    let id: String
    let personaId: String
    let personaName: String?
    let scenarioId: String
    let scenarioTitle: String?
    let language: String
    let targetPhoneE164: String?
    let phoneMasked: String?
    let callerFromNumber: String?
    let delaySeconds: Int
    let city: String?
    let contextNote: String?
    let status: String
    let alibi: GroundedAlibiDTO?
    let alibiText: String?
    let latency: LatencySummaryDTO?
    let transcriptStored: Bool?
    let createdAt: Date
    let endedAt: Date?
    let durationSeconds: Int?
    let durationMs: Int?

    enum CodingKeys: String, CodingKey {
        case id
        case personaId = "persona_id"
        case personaName = "persona_name"
        case scenarioId = "scenario_id"
        case scenarioTitle = "scenario_title"
        case language
        case targetPhoneE164 = "target_phone_e164"
        case phoneMasked = "phone_masked"
        case callerFromNumber = "caller_from_number"
        case delaySeconds = "delay_seconds"
        case city
        case contextNote = "context_note"
        case status
        case alibi
        case alibiText = "alibi_text"
        case latency
        case transcriptStored = "transcript_stored"
        case createdAt = "created_at"
        case endedAt = "ended_at"
        case durationSeconds = "duration_seconds"
        case durationMs = "duration_ms"
    }
}

nonisolated struct TranscriptTurnDTO: Codable, Sendable {
    let id: String?
    let turnIndex: Int?
    let speaker: String
    let text: String
    let timestampOffsetMs: Int?
    let interrupted: Bool?
    let clippedByBargeIn: Bool?
    let playedRatio: Double?
    let playedMs: Double?

    enum CodingKeys: String, CodingKey {
        case id
        case turnIndex = "turn_index"
        case speaker
        case text
        case timestampOffsetMs = "timestamp_offset_ms"
        case interrupted
        case clippedByBargeIn = "clipped_by_barge_in"
        case playedRatio = "played_ratio"
        case playedMs = "played_ms"
    }
}

nonisolated struct TranscriptResponseDTO: Codable, Sendable {
    let callId: String
    let stored: Bool?
    let turns: [TranscriptTurnDTO]

    enum CodingKeys: String, CodingKey {
        case callId = "call_id"
        case stored
        case turns
    }
}

nonisolated struct CallStreamEventDTO: Codable, Sendable {
    let id: String?
    let callId: String
    let status: String?
    let message: String?
    let error: String?
    let endReason: String?
    let vonageStatus: String?
    let alibi: GroundedAlibiDTO?
    let latency: LatencySummaryDTO?
    let transcriptTurn: TranscriptTurnDTO?
    let timestamp: Date?

    enum CodingKeys: String, CodingKey {
        case id
        case callId = "call_id"
        case status
        case message
        case error
        case endReason = "end_reason"
        case vonageStatus = "vonage_status"
        case alibi
        case latency
        case transcriptTurn = "transcript_turn"
        case timestamp
    }
}

nonisolated struct UpdateConsentRequestDTO: Codable, Sendable {
    let type: String
    let granted: Bool
    let transcriptStorage: Bool?

    init(type: String, granted: Bool) {
        self.type = type
        self.granted = granted
        self.transcriptStorage = (type == "transcript_storage") ? granted : nil
    }

    enum CodingKeys: String, CodingKey {
        case type
        case granted
        case transcriptStorage = "transcript_storage"
    }
}

nonisolated struct ConsentResponseDTO: Codable, Sendable {
    let type: String?
    let granted: Bool?
    let transcriptStorage: Bool?
    let updatedAt: Date

    enum CodingKeys: String, CodingKey {
        case type
        case granted
        case transcriptStorage = "transcript_storage"
        case updatedAt = "updated_at"
    }
}

nonisolated struct LatencyInsightsDTO: Codable, Sendable {
    let totalCallsAnalyzed: Int?
    let sampleCalls: Int?
    let overallP50Ms: Double?
    let totalTurnP50Ms: Double?
    let overallP95Ms: Double?
    let totalTurnP95Ms: Double?
    let speculativeHitRate: Double
    let topBottleneckStage: String?
    let dominantBottleneck: String?
    let recommendation: String?
    let recommendations: [String]?

    enum CodingKeys: String, CodingKey {
        case totalCallsAnalyzed = "total_calls_analyzed"
        case sampleCalls = "sample_calls"
        case overallP50Ms = "overall_p50_ms"
        case totalTurnP50Ms = "total_turn_p50_ms"
        case overallP95Ms = "overall_p95_ms"
        case totalTurnP95Ms = "total_turn_p95_ms"
        case speculativeHitRate = "speculative_hit_rate"
        case topBottleneckStage = "top_bottleneck_stage"
        case dominantBottleneck = "dominant_bottleneck"
        case recommendation
        case recommendations
    }
}

// MARK: - Backrooms Workflow DTOs

nonisolated struct DirectPhoneUpdateRequestDTO: Codable, Sendable {
    let phoneNumber: String

    enum CodingKeys: String, CodingKey {
        case phoneNumber = "phone_number"
    }
}

nonisolated struct CallerPersonaDTO: Codable, Sendable {
    let id: String
    let name: String
    let gender: String
    let age: String
    let voice: String
    let motivation: String
    let sortOrder: Int?

    enum CodingKeys: String, CodingKey {
        case id
        case name
        case gender
        case age
        case voice
        case motivation
        case sortOrder = "sort_order"
    }

    func toDomain() -> BackroomsCaller {
        BackroomsCaller(
            id: id,
            name: name,
            gender: CallerGender(rawValue: gender.uppercased()) ?? .female,
            age: CallerAge(rawValue: age.uppercased()) ?? .twenties,
            voice: VoiceUrgency(rawValue: voice.uppercased()) ?? .panicked,
            motivation: motivation
        )
    }
}

nonisolated struct CallerPersonaUpsertRequestDTO: Codable, Sendable {
    let name: String
    let gender: String
    let age: String
    let voice: String
    let motivation: String
}

nonisolated struct VoicePreviewRequestDTO: Codable, Sendable {
    let voice: String
    let gender: String
    let age: String
    let language: String
    let callerName: String?
    let motivation: String?

    init(
        voice: String,
        gender: String,
        age: String,
        language: String,
        callerName: String? = nil,
        motivation: String? = nil
    ) {
        self.voice = voice
        self.gender = gender
        self.age = age
        self.language = language
        self.callerName = callerName
        self.motivation = motivation
    }

    enum CodingKeys: String, CodingKey {
        case voice
        case gender
        case age
        case language
        case callerName = "caller_name"
        case motivation
    }
}

nonisolated struct MotivationSuggestRequestDTO: Codable, Sendable {
    let gender: String
    let age: String
    let voice: String
    let callerName: String?
    let language: String
    let previousMotivations: [String]
    let city: String?
    let includeLocalNews: Bool

    init(
        gender: String,
        age: String,
        voice: String,
        callerName: String? = nil,
        language: String = "en",
        previousMotivations: [String] = [],
        city: String? = nil,
        includeLocalNews: Bool = true
    ) {
        self.gender = gender
        self.age = age
        self.voice = voice
        self.callerName = callerName
        self.language = language
        self.previousMotivations = previousMotivations
        self.city = city
        self.includeLocalNews = includeLocalNews
    }

    enum CodingKeys: String, CodingKey {
        case gender
        case age
        case voice
        case callerName = "caller_name"
        case language
        case previousMotivations = "previous_motivations"
        case city
        case includeLocalNews = "include_local_news"
    }
}

nonisolated struct MotivationSuggestResponseDTO: Codable, Sendable {
    let motivation: String
    let source: String?
    let usedLocalNews: Bool?
    let newsHeadline: String?
    let newsUrl: String?
    let city: String?

    enum CodingKeys: String, CodingKey {
        case motivation
        case source
        case usedLocalNews = "used_local_news"
        case newsHeadline = "news_headline"
        case newsUrl = "news_url"
        case city
    }
}

nonisolated struct BackroomsCallCreateRequestDTO: Codable, Sendable {
    let callerId: String
    let callerName: String
    let gender: String
    let age: String
    let voice: String
    let motivation: String
    let delaySeconds: Int
    let targetPhone: String
    let language: String
    let city: String

    enum CodingKeys: String, CodingKey {
        case callerId = "caller_id"
        case callerName = "caller_name"
        case gender
        case age
        case voice
        case motivation
        case delaySeconds = "delay_seconds"
        case targetPhone = "target_phone"
        case language
        case city
    }
}

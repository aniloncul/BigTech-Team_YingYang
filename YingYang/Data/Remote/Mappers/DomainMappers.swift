import Foundation

nonisolated enum DomainMappers {
    static func map(_ dto: UserDTO) -> User {
        User(
            id: dto.id,
            email: dto.email,
            displayName: dto.displayName,
            verifiedPhone: dto.verifiedPhone.flatMap { GermanPhoneNumber(rawInput: $0) },
            defaultLanguage: dto.defaultLanguage.flatMap(VoiceLanguage.init(rawValue:)) ?? .en,
            transcriptStorageConsent: dto.transcriptStorageConsent ?? false,
            createdAt: dto.createdAt
        )
    }

    static func map(_ dto: AuthResponseDTO) -> AuthSession {
        AuthSession(
            accessToken: dto.accessToken,
            refreshToken: dto.refreshToken,
            user: map(dto.user)
        )
    }

    static func map(_ dto: PhoneVerifyStartDTO, fallbackE164: String = "") -> PhoneVerificationChallenge {
        PhoneVerificationChallenge(
            requestId: dto.requestId,
            e164: (dto.e164?.isEmpty == false ? dto.e164! : fallbackE164),
            expiresInSeconds: dto.expiresInSeconds ?? 300
        )
    }

    static func map(_ dto: PersonaDTO) -> Persona {
        let languageKeys = dto.supportedLanguages ?? dto.voiceIds.map { Array($0.keys) } ?? []
        let parsedLanguages = VoiceLanguage.allCases.filter { languageKeys.contains($0.rawValue) }
        let supportedLanguages = parsedLanguages.isEmpty ? VoiceLanguage.allCases : parsedLanguages

        var scripts: [VoiceLanguage: String] = [:]
        if let sampleScripts = dto.sampleScripts {
            for (key, value) in sampleScripts {
                if let lang = VoiceLanguage(rawValue: key) {
                    scripts[lang] = value
                }
            }
        }
        if scripts.isEmpty, let descriptions = dto.descriptions {
            for (key, value) in descriptions {
                if let lang = VoiceLanguage(rawValue: key) {
                    scripts[lang] = value
                }
            }
        }

        let resolvedName = dto.displayName ?? dto.name ?? displayNameForPersonaId(dto.id)
        let resolvedRole = dto.roleTitle ?? dto.roleLabel?["en"] ?? dto.roleLabel?.values.first ?? "Escape Caller"
        let resolvedDescription = dto.description ?? dto.descriptions?["en"] ?? dto.descriptions?.values.first ?? ""
        let resolvedTraits: [String]
        if let traits = dto.traits, !traits.isEmpty {
            resolvedTraits = traits
        } else if let tone = dto.defaultTone {
            resolvedTraits = tone
                .split(separator: "_")
                .map { $0.capitalized }
        } else {
            resolvedTraits = ["Natural", "EU Voice"]
        }
        let resolvedVoiceId = dto.voiceProfileId ?? dto.voiceIds?["en"] ?? dto.voiceIds?.values.first ?? dto.id

        return Persona(
            id: dto.id,
            name: resolvedName,
            roleTitle: resolvedRole,
            description: resolvedDescription,
            traits: resolvedTraits,
            supportedLanguages: supportedLanguages,
            sampleScripts: scripts,
            voiceProfileId: resolvedVoiceId
        )
    }

    static func map(_ dto: ScenarioDTO) -> EscapeScenario {
        let resolvedTitle = dto.title ?? dto.titles?["en"] ?? dto.titles?.values.first ?? displayTitleForScenarioId(dto.id)
        let resolvedAlibi = dto.defaultContextHint
            ?? dto.defaultAlibiPrompts?["en"]
            ?? dto.defaultAlibiPrompts?.values.first
            ?? "Urgent local interruption"
        let resolvedSubtitle = dto.subtitle ?? resolvedAlibi
        let resolvedUrgency: String
        if let badge = dto.urgencyBadge, !badge.isEmpty {
            resolvedUrgency = badge
        } else {
            switch dto.urgencyLevel?.lowercased() {
            case "high": resolvedUrgency = "High Urgency"
            case "medium": resolvedUrgency = "Graceful Exit"
            default: resolvedUrgency = "Instant Break"
            }
        }
        let resolvedRecommendedPersona = dto.recommendedPersonaId ?? defaultPersonaIdForScenarioId(dto.id)

        return EscapeScenario(
            id: dto.id,
            title: resolvedTitle,
            subtitle: resolvedSubtitle,
            defaultContextHint: resolvedAlibi,
            urgencyBadge: resolvedUrgency,
            recommendedPersonaId: resolvedRecommendedPersona
        )
    }

    static func map(_ dto: GroundedAlibiDTO) -> GroundedAlibi {
        GroundedAlibi(
            headline: dto.headline,
            summary: dto.summary,
            sourceLabel: dto.sourceLabel,
            city: dto.city,
            generatedAt: dto.generatedAt
        )
    }

    static func map(_ dto: LatencySummaryDTO) -> StageLatencySummary {
        StageLatencySummary(
            semanticVadMs: dto.semanticVadMs,
            speculativeLlmTtftMs: dto.speculativeLlmTtftMs,
            thinkingTokens: dto.thinkingTokens,
            thinkingMs: dto.thinkingMs,
            chunkerMs: dto.chunkerMs,
            gradiumTtsTtfbMs: dto.gradiumTtsTtfbMs,
            voiceToVoiceP50Ms: dto.voiceToVoiceP50Ms,
            voiceToVoiceP95Ms: dto.voiceToVoiceP95Ms,
            speculativeSavedMs: dto.speculativeSavedMs,
            bargeInClearAckMs: dto.bargeInClearAckMs
        )
    }

    static func map(_ dto: TranscriptTurnDTO) -> TranscriptTurn {
        let resolvedId = dto.id ?? "turn_\(dto.turnIndex ?? 0)_\(dto.speaker)"
        let resolvedOffset = dto.timestampOffsetMs ?? Int(dto.playedMs ?? 0)
        let resolvedInterrupted = dto.interrupted ?? dto.clippedByBargeIn ?? false
        let resolvedRatio = dto.playedRatio ?? (resolvedInterrupted ? 0.7 : 1.0)
        return TranscriptTurn(
            id: resolvedId,
            speaker: SpeakerRole(rawValue: dto.speaker) ?? .agent,
            text: dto.text,
            timestampOffsetMs: resolvedOffset,
            interrupted: resolvedInterrupted,
            playedRatio: resolvedRatio
        )
    }

    static func map(_ dto: CallDTO, turns: [TranscriptTurn] = []) -> EscapeCall {
        let resolvedAlibi: GroundedAlibi?
        if let alibiDTO = dto.alibi {
            resolvedAlibi = map(alibiDTO)
        } else if let alibiText = dto.alibiText, !alibiText.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            resolvedAlibi = GroundedAlibi(
                headline: dto.city.map { "\($0) Live Alibi" } ?? "Grounded Escape Alibi",
                summary: alibiText,
                sourceLabel: "Lifeline Warm Path · Tavily EU",
                city: dto.city,
                generatedAt: dto.createdAt
            )
        } else {
            resolvedAlibi = nil
        }

        let resolvedDuration = dto.durationSeconds ?? dto.durationMs.map { max(0, $0 / 1000) }

        return EscapeCall(
            id: dto.id,
            personaId: dto.personaId,
            personaName: dto.personaName ?? displayNameForPersonaId(dto.personaId),
            scenarioId: dto.scenarioId,
            scenarioTitle: dto.scenarioTitle ?? displayTitleForScenarioId(dto.scenarioId),
            language: VoiceLanguage(rawValue: dto.language) ?? .en,
            targetPhoneE164: dto.targetPhoneE164 ?? dto.phoneMasked ?? "+49",
            delaySeconds: dto.delaySeconds,
            city: dto.city,
            contextNote: dto.contextNote,
            status: mapCallStatus(dto.status),
            alibi: resolvedAlibi,
            latency: dto.latency.map(map),
            transcriptTurns: turns,
            transcriptStored: dto.transcriptStored ?? !turns.isEmpty,
            createdAt: dto.createdAt,
            endedAt: dto.endedAt,
            durationSeconds: resolvedDuration
        )
    }

    static func map(_ dto: CallStreamEventDTO) -> CallStreamEvent {
        let resolvedStatus: CallStatus
        if let rawStatus = dto.status {
            resolvedStatus = mapCallStatus(rawStatus)
        } else if dto.error != nil {
            resolvedStatus = .failed
        } else {
            resolvedStatus = .scheduled
        }

        let resolvedMessage: String
        if let message = dto.message, !message.isEmpty {
            resolvedMessage = message
        } else if let error = dto.error, !error.isEmpty {
            resolvedMessage = "Call failed: \(error)"
        } else if let endReason = dto.endReason, !endReason.isEmpty {
            resolvedMessage = "\(resolvedStatus.displayTitle) (\(endReason))"
        } else if let vonageStatus = dto.vonageStatus, !vonageStatus.isEmpty {
            resolvedMessage = "Vonage EU PSTN · \(vonageStatus.capitalized)"
        } else {
            resolvedMessage = resolvedStatus.displayTitle
        }

        return CallStreamEvent(
            id: dto.id ?? UUID().uuidString,
            callId: dto.callId,
            status: resolvedStatus,
            message: resolvedMessage,
            alibi: dto.alibi.map(map),
            latency: dto.latency.map(map),
            transcriptTurn: dto.transcriptTurn.map(map),
            timestamp: dto.timestamp ?? Date()
        )
    }

    static func map(_ dto: TranscriptResponseDTO) -> TranscriptResult {
        TranscriptResult(
            callId: dto.callId,
            stored: dto.stored ?? true,
            turns: dto.turns.map(map)
        )
    }

    static func map(_ dto: ConsentResponseDTO) -> PrivacyConsent {
        let resolvedType = dto.type.flatMap(ConsentType.init(rawValue:)) ?? .transcriptStorage
        let resolvedGranted = dto.granted ?? dto.transcriptStorage ?? false
        return PrivacyConsent(
            type: resolvedType,
            granted: resolvedGranted,
            updatedAt: dto.updatedAt
        )
    }

    static func map(_ dto: LatencyInsightsDTO) -> LatencyInsights {
        LatencyInsights(
            totalCallsAnalyzed: dto.totalCallsAnalyzed ?? dto.sampleCalls ?? 0,
            overallP50Ms: dto.overallP50Ms ?? dto.totalTurnP50Ms ?? 0,
            overallP95Ms: dto.overallP95Ms ?? dto.totalTurnP95Ms ?? 0,
            speculativeHitRate: dto.speculativeHitRate,
            topBottleneckStage: dto.topBottleneckStage ?? dto.dominantBottleneck ?? "none",
            recommendation: dto.recommendation
                ?? dto.recommendations?.first
                ?? "Keep thinking_budget=0 on Gemini Flash-Lite and Gradium EU PCM 16kHz active."
        )
    }

    private static func mapCallStatus(_ raw: String) -> CallStatus {
        switch raw.lowercased() {
        case "scheduled": .scheduled
        case "grounding": .grounding
        case "dialing": .dialing
        case "ringing": .ringing
        case "answered", "greeting", "in_conversation", "connected": .connected
        case "completed": .completed
        case "cancelled": .cancelled
        case "failed": .failed
        default: CallStatus(rawValue: raw.lowercased()) ?? .scheduled
        }
    }

    private static func displayNameForPersonaId(_ id: String) -> String {
        switch id {
        case "boss", "persona_marcus": "Marcus Weber"
        case "mom", "persona_clara": "Sabine"
        case "courier", "persona_lukas": "Lukas (Express Courier)"
        default: id.capitalized
        }
    }

    private static func displayTitleForScenarioId(_ id: String) -> String {
        switch id {
        case "boring_meeting": "Boring / Endless Meeting"
        case "bad_date": "Awkward Date Exit"
        case "unwanted_chat", "unwanted_conversation": "Unwanted Small Talk"
        default: id.replacingOccurrences(of: "_", with: " ").capitalized
        }
    }

    private static func defaultPersonaIdForScenarioId(_ id: String) -> String {
        switch id {
        case "boring_meeting": "boss"
        case "bad_date": "mom"
        case "unwanted_chat", "unwanted_conversation": "courier"
        default: "boss"
        }
    }
}

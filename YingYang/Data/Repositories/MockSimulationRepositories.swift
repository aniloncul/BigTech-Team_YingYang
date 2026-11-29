import Foundation

actor MockSimulationStore {
    private let keychain: any KeychainStoreProtocol
    private let preferences: any UserPreferencesStoreProtocol

    private var user: User?
    private var pendingPhoneE164: String?
    private var pendingRequestId: String?
    private var calls: [EscapeCall]
    private var cancelledCallIds: Set<String> = []

    let personas: [Persona] = [
        Persona(
            id: "persona_marcus",
            name: "Marcus Weber",
            roleTitle: "VP Engineering · Urgent Boss",
            description: "Direct, calm authority for stepping out of endless meetings or tense social moments.",
            traits: ["Authoritative", "Concise", "Closed Questions"],
            supportedLanguages: VoiceLanguage.allCases,
            sampleScripts: [
                .en: "Hey, sorry to interrupt — production deploy just flagged a P1 issue. Can you step into the hall right now?",
                .de: "Hey, tut mir leid zu stören — beim Production-Deploy gab es gerade einen Vorfall. Kannst du kurz rausgehen?",
                .fr: "Salut, désolé de te couper — on a une alerte critique en prod. Tu peux sortir deux minutes ?",
                .pt: "Oi, desculpa interromper — deu um alerta crítico no deploy. Você consegue sair um minuto agora?",
                .es: "Oye, perdón por interrumpir — acaba de saltar una alerta en producción. ¿Puedes salir un momento?"
            ],
            voiceProfileId: "gradium_eu_marcus"
        ),
        Persona(
            id: "persona_clara",
            name: "Clara Lindqvist",
            roleTitle: "Building Concierge · Parcel & Keys",
            description: "Warm, practical neighbor or concierge calling about an urgent delivery or building access.",
            traits: ["Friendly", "Everyday Alibi", "Natural"],
            supportedLanguages: VoiceLanguage.allCases,
            sampleScripts: [
                .en: "Hi! DHL Express is at the courtyard gate with your signature-required package — can you come down or call me back?",
                .de: "Hallo! Der DHL-Kurier steht unten am Hoftor mit einem Einschreiben — kannst du kurz telefonieren?",
                .fr: "Bonjour ! Le livreur est devant l'immeuble avec un colis recommandé, tu peux descendre ?",
                .pt: "Oi! O entregador está aqui na portaria com uma encomenda urgente — você consegue atender agora?",
                .es: "¡Hola! El repartidor está en el portal con un paquete certificado, ¿puedes bajar un momento?"
            ],
            voiceProfileId: "gradium_eu_clara"
        ),
        Persona(
            id: "persona_lukas",
            name: "Dr. Lukas Becker",
            roleTitle: "Practice Coordinator · Urgent Slot",
            description: "Polite medical or logistics coordinator offering a last-minute appointment or transit change.",
            traits: ["Polite", "Credible", "Time-Sensitive"],
            supportedLanguages: VoiceLanguage.allCases,
            sampleScripts: [
                .en: "Good evening, we just had an urgent cancellation for tomorrow morning and need your confirmation in two minutes.",
                .de: "Guten Abend, bei uns ist kurzfristig ein Termin ausgefallen — wir bräuchten kurz Ihre Rückmeldung.",
                .fr: "Bonsoir, un créneau vient de se libérer en urgence demain matin, pouvez-vous confirmer ?",
                .pt: "Boa noite, abriu uma vaga de última hora amanhã cedo e precisamos da sua confirmação.",
                .es: "Buenas noches, se ha liberado una cita urgente mañana temprano y necesitamos su confirmación."
            ],
            voiceProfileId: "gradium_eu_lukas"
        )
    ]

    let scenarios: [EscapeScenario] = [
        EscapeScenario(
            id: "boring_meeting",
            title: "Boring Meeting",
            subtitle: "Step out of a stalled sync or overtime workshop without awkwardness.",
            defaultContextHint: "Urgent incident bridge or client callback",
            urgencyBadge: "High Credibility",
            recommendedPersonaId: "persona_marcus"
        ),
        EscapeScenario(
            id: "bad_date",
            title: "Bad Date",
            subtitle: "Exit gracefully with a natural courier, flatmate, or transit emergency.",
            defaultContextHint: "Locked-out flatmate or late courier delivery",
            urgencyBadge: "Graceful Exit",
            recommendedPersonaId: "persona_clara"
        ),
        EscapeScenario(
            id: "unwanted_conversation",
            title: "Unwanted Conversation",
            subtitle: "Break away immediately from a draining hallway or networking chat.",
            defaultContextHint: "Time-sensitive confirmation required right now",
            urgencyBadge: "Instant Break",
            recommendedPersonaId: "persona_lukas"
        )
    ]

    init(keychain: any KeychainStoreProtocol, preferences: any UserPreferencesStoreProtocol) {
        self.keychain = keychain
        self.preferences = preferences
        self.user = preferences.loadCachedUser()

        let now = Date()
        let firstCallAlibi = GroundedAlibi(
            headline: "Berlin S-Bahn S3 signal disruption at Ostkreuz",
            summary: "Tavily Ringing-Window Grounding detected a 14-minute S3 delay near Ostkreuz and framed an urgent key handoff alibi.",
            sourceLabel: "Tavily EU Search · Berlin Transit",
            city: "Berlin",
            generatedAt: now.addingTimeInterval(-3600)
        )
        let firstCallLatency = StageLatencySummary(
            semanticVadMs: 92,
            speculativeLlmTtftMs: 118,
            thinkingTokens: 0,
            thinkingMs: 0,
            chunkerMs: 34,
            gradiumTtsTtfbMs: 81,
            voiceToVoiceP50Ms: 468,
            voiceToVoiceP95Ms: 742,
            speculativeSavedMs: 194,
            bargeInClearAckMs: 38
        )
        let firstTurns: [TranscriptTurn] = [
            TranscriptTurn(
                id: "t1",
                speaker: .agent,
                text: "Hey, sorry to interrupt — S-Bahn S3 is stuck at Ostkreuz and the courier won't wait past 19:15. Can you step out now?",
                timestampOffsetMs: 400,
                interrupted: false,
                playedRatio: 1.0
            ),
            TranscriptTurn(
                id: "t2",
                speaker: .user,
                text: "Oh no, really? Okay, give me thirty seconds, I'm leaving the room right now.",
                timestampOffsetMs: 5200,
                interrupted: false,
                playedRatio: 1.0
            ),
            TranscriptTurn(
                id: "t3",
                speaker: .agent,
                text: "Perfect, stay on the line while you grab your coat — I'll keep talking so it sounds urgent.",
                timestampOffsetMs: 7800,
                interrupted: true,
                playedRatio: 0.72
            )
        ]

        let secondCallLatency = StageLatencySummary(
            semanticVadMs: 88,
            speculativeLlmTtftMs: 109,
            thinkingTokens: 0,
            thinkingMs: 0,
            chunkerMs: 29,
            gradiumTtsTtfbMs: 74,
            voiceToVoiceP50Ms: 441,
            voiceToVoiceP95Ms: 689,
            speculativeSavedMs: 212,
            bargeInClearAckMs: nil
        )

        self.calls = [
            EscapeCall(
                id: "call_sim_001",
                personaId: "persona_clara",
                personaName: "Clara Lindqvist",
                scenarioId: "bad_date",
                scenarioTitle: "Bad Date",
                language: .en,
                targetPhoneE164: "+4917612345678",
                delaySeconds: 0,
                city: "Berlin",
                contextNote: "Dinner near Hackescher Markt",
                status: .completed,
                alibi: firstCallAlibi,
                latency: firstCallLatency,
                transcriptTurns: firstTurns,
                transcriptStored: true,
                createdAt: now.addingTimeInterval(-3650),
                endedAt: now.addingTimeInterval(-3540),
                durationSeconds: 110
            ),
            EscapeCall(
                id: "call_sim_002",
                personaId: "persona_marcus",
                personaName: "Marcus Weber",
                scenarioId: "boring_meeting",
                scenarioTitle: "Boring Meeting",
                language: .de,
                targetPhoneE164: "+4917612345678",
                delaySeconds: 30,
                city: "Munich",
                contextNote: "Quarterly budget alignment",
                status: .completed,
                alibi: GroundedAlibi(
                    headline: "Munich U6 signal check & staging release alert",
                    summary: "Pre-warmed German opening line blending a staging deploy alert with U6 Marienplatz transit timing.",
                    sourceLabel: "Tavily EU Search · Munich",
                    city: "Munich",
                    generatedAt: now.addingTimeInterval(-86400)
                ),
                latency: secondCallLatency,
                transcriptTurns: [],
                transcriptStored: false,
                createdAt: now.addingTimeInterval(-86450),
                endedAt: now.addingTimeInterval(-86365),
                durationSeconds: 85
            )
        ]
    }

    func signIn(email: String, name: String) -> AuthSession {
        let existing = user ?? preferences.loadCachedUser()
        let createdUser = User(
            id: existing?.id ?? "usr_eu_\(UUID().uuidString.prefix(8))",
            email: email,
            displayName: name,
            verifiedPhone: existing?.verifiedPhone,
            defaultLanguage: preferences.defaultLanguage,
            transcriptStorageConsent: preferences.transcriptConsentGranted,
            createdAt: existing?.createdAt ?? Date()
        )
        self.user = createdUser
        let accessToken = "sim_access_\(UUID().uuidString)"
        let refreshToken = "sim_refresh_\(UUID().uuidString)"
        keychain.saveAccessToken(accessToken)
        keychain.saveRefreshToken(refreshToken)
        preferences.saveCachedUser(createdUser)
        return AuthSession(accessToken: accessToken, refreshToken: refreshToken, user: createdUser)
    }

    func currentUser() -> User? {
        if let user { return user }
        guard keychain.readAccessToken() != nil else { return nil }
        let cached = preferences.loadCachedUser()
        self.user = cached
        return cached
    }

    func logout() {
        keychain.clearTokens()
        preferences.saveCachedUser(nil)
        self.user = nil
    }

    func deleteAccount() {
        keychain.clearTokens()
        preferences.resetAll()
        self.user = nil
        self.calls = []
    }

    func startPhoneVerification(_ phone: GermanPhoneNumber) -> PhoneVerificationChallenge {
        let reqId = "ver_\(UUID().uuidString.prefix(8))"
        self.pendingPhoneE164 = phone.e164
        self.pendingRequestId = reqId
        return PhoneVerificationChallenge(requestId: reqId, e164: phone.e164, expiresInSeconds: 300)
    }

    func checkPhoneVerification(requestId: String, code: String) throws -> User {
        guard requestId == pendingRequestId, let phoneE164 = pendingPhoneE164 else {
            throw AppError.validation("Verification session expired. Request a new code.")
        }
        guard code.count == 6, code.allSatisfy(\.isNumber) else {
            throw AppError.validation("Enter any 6 digits (e.g. 123456) in Simulated mode.")
        }
        let verifiedPhone = GermanPhoneNumber(validatedE164: phoneE164)
        let current = currentUser() ?? User(
            id: "usr_sim_01",
            email: "alex.mueller@lifeline-dev.de",
            displayName: "Alex Mueller",
            verifiedPhone: verifiedPhone,
            defaultLanguage: preferences.defaultLanguage,
            transcriptStorageConsent: preferences.transcriptConsentGranted,
            createdAt: Date()
        )
        let updated = User(
            id: current.id,
            email: current.email,
            displayName: current.displayName,
            verifiedPhone: verifiedPhone,
            defaultLanguage: current.defaultLanguage,
            transcriptStorageConsent: current.transcriptStorageConsent,
            createdAt: current.createdAt
        )
        self.user = updated
        preferences.saveCachedUser(updated)
        return updated
    }

    func updateConsent(type: ConsentType, granted: Bool) -> PrivacyConsent {
        if type == .transcriptStorage {
            preferences.transcriptConsentGranted = granted
            if let current = currentUser() {
                let updated = User(
                    id: current.id,
                    email: current.email,
                    displayName: current.displayName,
                    verifiedPhone: current.verifiedPhone,
                    defaultLanguage: current.defaultLanguage,
                    transcriptStorageConsent: granted,
                    createdAt: current.createdAt
                )
                self.user = updated
                preferences.saveCachedUser(updated)
            }
        }
        return PrivacyConsent(type: type, granted: granted, updatedAt: Date())
    }

    func createEscapeCall(configuration: EscapeCallConfiguration) throws -> EscapeCall {
        let activeUser = currentUser()
        let targetPhone = activeUser?.verifiedPhone?.e164 ?? "+4917612345678"
        let persona = personas.first(where: { $0.id == configuration.personaId }) ?? personas[0]
        let scenario = scenarios.first(where: { $0.id == configuration.scenarioId }) ?? scenarios[0]

        let call = EscapeCall(
            id: "call_sim_\(UUID().uuidString.prefix(8))",
            personaId: persona.id,
            personaName: persona.name,
            scenarioId: scenario.id,
            scenarioTitle: scenario.title,
            language: configuration.language,
            targetPhoneE164: targetPhone,
            delaySeconds: configuration.delaySeconds,
            city: configuration.city?.trimmingCharacters(in: .whitespacesAndNewlines).nilIfEmpty,
            contextNote: configuration.contextNote?.trimmingCharacters(in: .whitespacesAndNewlines).nilIfEmpty,
            status: .scheduled,
            alibi: nil,
            latency: nil,
            transcriptTurns: [],
            transcriptStored: preferences.transcriptConsentGranted,
            createdAt: Date(),
            endedAt: nil,
            durationSeconds: nil
        )
        calls.insert(call, at: 0)
        return call
    }

    func cancelCall(callId: String) -> EscapeCall? {
        cancelledCallIds.insert(callId)
        guard let index = calls.firstIndex(where: { $0.id == callId }) else { return nil }
        let existing = calls[index]
        let updated = EscapeCall(
            id: existing.id,
            personaId: existing.personaId,
            personaName: existing.personaName,
            scenarioId: existing.scenarioId,
            scenarioTitle: existing.scenarioTitle,
            language: existing.language,
            targetPhoneE164: existing.targetPhoneE164,
            delaySeconds: existing.delaySeconds,
            city: existing.city,
            contextNote: existing.contextNote,
            status: .cancelled,
            alibi: existing.alibi,
            latency: existing.latency,
            transcriptTurns: existing.transcriptTurns,
            transcriptStored: existing.transcriptStored,
            createdAt: existing.createdAt,
            endedAt: Date(),
            durationSeconds: nil
        )
        calls[index] = updated
        return updated
    }

    func isCancelled(callId: String) -> Bool {
        cancelledCallIds.contains(callId)
    }

    func updateCall(_ updated: EscapeCall) {
        if let index = calls.firstIndex(where: { $0.id == updated.id }) {
            calls[index] = updated
        }
    }

    func listCalls() -> [EscapeCall] {
        calls
    }

    func getCall(callId: String) -> EscapeCall? {
        calls.first(where: { $0.id == callId })
    }

    func transcript(for callId: String) -> TranscriptResult {
        let call = getCall(callId: callId)
        let consent = call?.transcriptStored ?? false
        return TranscriptResult(
            callId: callId,
            stored: consent,
            turns: consent ? (call?.transcriptTurns ?? []) : []
        )
    }

    func latencyInsights() -> LatencyInsights {
        let completed = calls.filter { $0.latency != nil }
        let p50Values = completed.compactMap { $0.latency?.voiceToVoiceP50Ms }
        let p95Values = completed.compactMap { $0.latency?.voiceToVoiceP95Ms }
        let avgP50 = p50Values.isEmpty ? 454 : p50Values.reduce(0, +) / Double(p50Values.count)
        let avgP95 = p95Values.isEmpty ? 715 : p95Values.reduce(0, +) / Double(p95Values.count)

        return LatencyInsights(
            totalCallsAnalyzed: max(1, completed.count),
            overallP50Ms: avgP50,
            overallP95Ms: avgP95,
            speculativeHitRate: 0.86,
            topBottleneckStage: "LLM Speculative TTFT",
            recommendation: "Keep thinking_budget=0 on Gemini Flash-Lite and Gradium EU Frankfurt PCM 16kHz zero-resample active."
        )
    }

    func makeGroundedAlibi(for call: EscapeCall) -> GroundedAlibi {
        let city = call.city ?? "Berlin"
        let headline: String
        let summary: String

        switch city.lowercased() {
        case let value where value.contains("munich") || value.contains("münchen"):
            headline = "Munich S-Bahn Stammstrecke signal delay near Hackerbrücke"
            summary = "Tavily Ringing-Window Grounding found live S-Bahn congestion near Hackerbrücke and adapted \(call.personaName)'s opening excuse."
        case let value where value.contains("hamburg"):
            headline = "Hamburg U3 Landungsbrücken & Elbtunnel traffic alert"
            summary = "Tavily Ringing-Window Grounding pulled Hamburg transit updates so \(call.personaName) references a realistic arrival issue."
        case let value where value.contains("frankfurt"):
            headline = "Frankfurt Hbf S-Bahn track change & courier handoff"
            summary = "Tavily Ringing-Window Grounding enriched the opening prompt with Frankfurt Hauptbahnhof transit timing."
        default:
            headline = "\(city) S-Bahn S3 signal issue near Ostkreuz"
            summary = "Tavily Ringing-Window Grounding fetched local \(city) transit & weather context in 1.4s during the ringing window (0 ms hot-path delay)."
        }

        return GroundedAlibi(
            headline: headline,
            summary: summary,
            sourceLabel: "Tavily EU Search · \(city)",
            city: city,
            generatedAt: Date()
        )
    }

    func makeSimulatedTranscript(for call: EscapeCall, alibi: GroundedAlibi) -> [TranscriptTurn] {
        let persona = personas.first(where: { $0.id == call.personaId }) ?? personas[0]
        let opening = persona.sampleLine(for: call.language)
        return [
            TranscriptTurn(
                id: "turn_\(UUID().uuidString.prefix(6))",
                speaker: .agent,
                text: "\(opening) (\(alibi.headline))",
                timestampOffsetMs: 320,
                interrupted: false,
                playedRatio: 1.0
            ),
            TranscriptTurn(
                id: "turn_\(UUID().uuidString.prefix(6))",
                speaker: .user,
                text: "Got it, I'm stepping out right now — stay on the line for 30 seconds.",
                timestampOffsetMs: 4600,
                interrupted: false,
                playedRatio: 1.0
            ),
            TranscriptTurn(
                id: "turn_\(UUID().uuidString.prefix(6))",
                speaker: .agent,
                text: "On it. Walk toward the exit and let me know once you're clear.",
                timestampOffsetMs: 6900,
                interrupted: false,
                playedRatio: 1.0
            )
        ]
    }
}

nonisolated final class MockAuthRepository: AuthRepository, Sendable {
    private let store: MockSimulationStore

    init(store: MockSimulationStore) {
        self.store = store
    }

    func authenticateWithGoogle(
        idToken: String?,
        authorizationCode: String?,
        codeVerifier: String?,
        redirectURI: String?
    ) async throws -> AuthSession {
        try await Task.sleep(for: .milliseconds(350))
        return await store.signIn(email: "alex.mueller@gmail.com", name: "Alex Mueller")
    }

    func authenticateDeveloperDemo(email: String?, name: String?) async throws -> AuthSession {
        try await Task.sleep(for: .milliseconds(200))
        return await store.signIn(
            email: email ?? "alex.mueller@lifeline-dev.de",
            name: name ?? "Alex Mueller"
        )
    }

    func refreshSession() async throws -> AuthSession {
        guard let user = await store.currentUser() else {
            throw AppError.unauthorized
        }
        return AuthSession(accessToken: "sim_refreshed", refreshToken: "sim_refresh", user: user)
    }

    func currentUser() async throws -> User? {
        await store.currentUser()
    }

    func logout() async {
        await store.logout()
    }

    func deleteAccount() async throws {
        try await Task.sleep(for: .milliseconds(300))
        await store.deleteAccount()
    }
}

nonisolated final class MockPhoneRepository: PhoneRepository, Sendable {
    private let store: MockSimulationStore

    init(store: MockSimulationStore) {
        self.store = store
    }

    func startVerification(phone: GermanPhoneNumber) async throws -> PhoneVerificationChallenge {
        try await Task.sleep(for: .milliseconds(300))
        return await store.startPhoneVerification(phone)
    }

    func checkVerification(requestId: String, code: String) async throws -> User {
        try await Task.sleep(for: .milliseconds(300))
        return try await store.checkPhoneVerification(requestId: requestId, code: code)
    }
}

nonisolated final class MockCatalogRepository: CatalogRepository, Sendable {
    private let store: MockSimulationStore

    init(store: MockSimulationStore) {
        self.store = store
    }

    func fetchPersonas() async throws -> [Persona] {
        store.personas
    }

    func fetchScenarios() async throws -> [EscapeScenario] {
        store.scenarios
    }
}

nonisolated final class MockCallRepository: CallRepository, Sendable {
    private let store: MockSimulationStore
    private let preferences: any UserPreferencesStoreProtocol

    init(store: MockSimulationStore, preferences: any UserPreferencesStoreProtocol) {
        self.store = store
        self.preferences = preferences
    }

    func triggerEscapeCall(configuration: EscapeCallConfiguration) async throws -> EscapeCall {
        try await Task.sleep(for: .milliseconds(250))
        return try await store.createEscapeCall(configuration: configuration)
    }

    func cancelCall(callId: String) async throws -> EscapeCall {
        try await Task.sleep(for: .milliseconds(200))
        guard let cancelled = await store.cancelCall(callId: callId) else {
            throw AppError.validation("Call not found.")
        }
        return cancelled
    }

    func fetchCalls() async throws -> [EscapeCall] {
        await store.listCalls()
    }

    func fetchCallDetail(callId: String) async throws -> EscapeCall {
        guard let call = await store.getCall(callId: callId) else {
            throw AppError.validation("Call not found.")
        }
        return call
    }

    func fetchTranscript(callId: String) async throws -> TranscriptResult {
        await store.transcript(for: callId)
    }

    func fetchLatencyInsights() async throws -> LatencyInsights {
        await store.latencyInsights()
    }

    func streamCallEvents(callId: String) -> AsyncThrowingStream<CallStreamEvent, Error> {
        AsyncThrowingStream { continuation in
            let task = Task {
                guard var currentCall = await store.getCall(callId: callId) else {
                    continuation.finish()
                    return
                }

                let alibi = await store.makeGroundedAlibi(for: currentCall)
                let consentGranted = preferences.transcriptConsentGranted
                let turns = consentGranted
                    ? await store.makeSimulatedTranscript(for: currentCall, alibi: alibi)
                    : []
                let latency = StageLatencySummary(
                    semanticVadMs: 86,
                    speculativeLlmTtftMs: 112,
                    thinkingTokens: 0,
                    thinkingMs: 0,
                    chunkerMs: 31,
                    gradiumTtsTtfbMs: 78,
                    voiceToVoiceP50Ms: 448,
                    voiceToVoiceP95Ms: 718,
                    speculativeSavedMs: 205,
                    bargeInClearAckMs: 36
                )

                let waitStepMs = currentCall.delaySeconds > 0 ? 1200 : 650

                let steps: [(CallStatus, String, GroundedAlibi?, StageLatencySummary?, TranscriptTurn?, Int)] = [
                    (.scheduled, "Call scheduled · EU Frankfurt gateway ready", nil, nil, nil, waitStepMs),
                    (.grounding, "Tavily Ringing-Window Grounding · Searching \(currentCall.city ?? "Berlin") live context", alibi, nil, nil, 950),
                    (.dialing, "Dialing \(GermanPhoneNumber(validatedE164: currentCall.targetPhoneE164).maskedDisplay) via Vonage EU PSTN", alibi, nil, nil, 950),
                    (.ringing, "Phone ringing · Gradium TTS opening pre-warmed (0 ms hot-path)", alibi, nil, nil, 1300),
                    (.connected, "Connected · 80 ms Semantic VAD & Speculative Gemini Flash-Lite active", alibi, nil, turns.first, 1500),
                    (.connected, "Active dialogue · Barge-in & adaptive chunker streaming", alibi, nil, turns.dropFirst().first, 1400),
                    (.completed, "Call completed · ClickHouse telemetry flushed (448 ms p50)", alibi, latency, turns.last, 400)
                ]

                for (status, message, stepAlibi, stepLatency, turn, sleepMs) in steps {
                    if Task.isCancelled { break }
                    if await store.isCancelled(callId: callId) {
                        continuation.yield(
                            CallStreamEvent(
                                id: UUID().uuidString,
                                callId: callId,
                                status: .cancelled,
                                message: "Escape call cancelled before pickup.",
                                alibi: currentCall.alibi,
                                latency: nil,
                                transcriptTurn: nil,
                                timestamp: Date()
                            )
                        )
                        continuation.finish()
                        return
                    }

                    var updatedTurns = currentCall.transcriptTurns
                    if let turn, !updatedTurns.contains(where: { $0.id == turn.id }) {
                        updatedTurns.append(turn)
                    }

                    currentCall = EscapeCall(
                        id: currentCall.id,
                        personaId: currentCall.personaId,
                        personaName: currentCall.personaName,
                        scenarioId: currentCall.scenarioId,
                        scenarioTitle: currentCall.scenarioTitle,
                        language: currentCall.language,
                        targetPhoneE164: currentCall.targetPhoneE164,
                        delaySeconds: currentCall.delaySeconds,
                        city: currentCall.city,
                        contextNote: currentCall.contextNote,
                        status: status,
                        alibi: stepAlibi ?? currentCall.alibi,
                        latency: stepLatency ?? currentCall.latency,
                        transcriptTurns: updatedTurns,
                        transcriptStored: consentGranted,
                        createdAt: currentCall.createdAt,
                        endedAt: status == .completed ? Date() : nil,
                        durationSeconds: status == .completed ? 42 : nil
                    )
                    await store.updateCall(currentCall)

                    continuation.yield(
                        CallStreamEvent(
                            id: UUID().uuidString,
                            callId: callId,
                            status: status,
                            message: message,
                            alibi: stepAlibi,
                            latency: stepLatency,
                            transcriptTurn: turn,
                            timestamp: Date()
                        )
                    )

                    try? await Task.sleep(for: .milliseconds(sleepMs))
                }

                continuation.finish()
            }

            continuation.onTermination = { _ in
                task.cancel()
            }
        }
    }
}

nonisolated final class MockConsentRepository: ConsentRepository, Sendable {
    private let store: MockSimulationStore

    init(store: MockSimulationStore) {
        self.store = store
    }

    func updateConsent(type: ConsentType, granted: Bool) async throws -> PrivacyConsent {
        try await Task.sleep(for: .milliseconds(180))
        return await store.updateConsent(type: type, granted: granted)
    }
}

private extension String {
    nonisolated var nilIfEmpty: String? {
        isEmpty ? nil : self
    }
}

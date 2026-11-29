import Foundation

nonisolated enum BackroomsPhoneFormatting {
    static func normalizeE164(countryCode: String, nationalNumber: String) -> String {
        let codeDigits = countryCode.filter(\.isNumber)
        var localDigits = nationalNumber.filter(\.isNumber)
        while localDigits.hasPrefix("0") && localDigits.count > 1 {
            localDigits.removeFirst()
        }
        return "+\(codeDigits)\(localDigits)"
    }

    static func isValidNationalNumber(_ nationalNumber: String) -> Bool {
        nationalNumber.filter(\.isNumber).count >= 7
    }
}

nonisolated enum BackroomsFallbackMotivations {
    static func suggest(
        gender: CallerGender,
        age: CallerAge,
        voice: VoiceUrgency,
        previousMotivations: [String]
    ) -> String {
        _ = gender
        let pool: [String]
        switch (age, voice) {
        case (.twenties, .panicked):
            pool = [
                "Locked myself out in pajamas with melting groceries — come let me in right now",
                "My car just died two blocks away in the rain — need you to come jump-start it now",
                "Kitchen sink pipe popped loose and water is everywhere — get over here fast",
            ]
        case (.twenties, .rushed):
            pool = [
                "Double-parked downstairs with your boxes — come out before I get ticketed",
                "Grabbed your spare keys by mistake and my train leaves in five minutes — meet me outside",
                "My ride is idling outside with your bag — step out for two minutes right now",
            ]
        case (.twenties, .frantic):
            pool = [
                "Smoke alarm won't stop screaming from burnt dinner and the landlord is walking up — help now",
                "Dropped my phone in a puddle and got stranded around the corner — come outside now",
                "Roommate deadbolted the door from inside and won't wake up — need the spare key immediately",
            ]
        case (.twenties, .urgent):
            pool = [
                "Landlord showed up unannounced for an inspection — need you on the line right now",
                "Group project file corrupted ten minutes before submission — step outside so we can fix it",
                "Registered package is going back to the depot in five minutes — come down now",
            ]
        case (.twenties, .worried):
            pool = [
                "My car started making a loud grinding noise two streets away — can you step out and help?",
                "Think I left the stove on before leaving the apartment — please step out so we can check",
                "Got an uneasy feeling walking back alone in the dark — stay on the line and meet me outside",
            ]
        case (.thirties, .panicked):
            pool = [
                "Coffee spilled across the shared client laptop right before the demo — step out immediately",
                "Locked myself on the balcony while dinner is still on the stove — come over right now",
                "Parking garage gate is locking in five minutes and my badge stopped working — need yours now",
            ]
        case (.thirties, .rushed):
            pool = [
                "Downstairs with your couch delivery — driver only gives us five minutes to sign",
                "In a cab circling the block with your passport — step out to the curb right now",
                "Outside your building with the spare keys you needed — come grab them before my train leaves",
            ]
        case (.thirties, .frantic):
            pool = [
                "Production deploy just failed and nobody else has the rollback key — get on this call now",
                "Building water shutoff starts in ten minutes and our hallway valve is leaking — come now",
                "Catering van went to the wrong address with the entire order — step outside immediately",
            ]
        case (.thirties, .urgent):
            pool = [
                "Client deck broke right before the board review — need you on a call in five minutes",
                "Property manager needs your verbal confirmation right now or the repair gets pushed a month",
                "Courier won't release your registered envelope without you downstairs in two minutes",
            ]
        case (.thirties, .worried):
            pool = [
                "The dog slipped past the gate into the courtyard — can you come help me coax him back?",
                "Saw a strange maintenance notice taped to our apartment door — can you step out so we talk?",
                "Got a weird alert on our shared travel booking — please step outside for a quick minute",
            ]
        case (.forties, .panicked):
            pool = [
                "The client moved the executive pitch up by an hour and the slides won't open — step out now",
                "Basement sump pump just tripped during the storm — need you home immediately",
                "Locked the car with the engine running two blocks away — come bring the spare key now",
            ]
        case (.forties, .rushed):
            pool = [
                "Standing outside the main entrance with the signed contracts — I only have three minutes",
                "Contractor showed up early and leaves in ten minutes if nobody unlocks the garage — step out",
                "Double-parked out front with your laptop bag — come grab it right now",
            ]
        case (.forties, .frantic):
            pool = [
                "The live server went down mid-demo and finance is demanding answers right now — step outside",
                "Garage door jammed halfway open right before the downpour — drop everything and come help",
                "Keynote speaker cancelled last minute and the host needs your sign-off immediately",
            ]
        case (.forties, .urgent):
            pool = [
                "VP just asked for final approval on the budget sheet — need you on the line immediately",
                "Building security flagged an issue with your parked car — step outside and move it now",
                "Legal needs a two-minute verbal confirmation before the filing deadline closes",
            ]
        case (.forties, .worried):
            pool = [
                "The roof repair crew found a leak above the hallway — could you step outside so we decide?",
                "Neighbor called saying our alarm panel keeps beeping — can you step out for two minutes?",
                "Car warning light just came on halfway back — could you step outside and talk me through it?",
            ]
        case (.fiftiesUp, .panicked):
            pool = [
                "Dog ate something off the kitchen counter — I need you to come over right now",
                "The kitchen faucet handle snapped off and water is spraying everywhere — come help immediately",
                "Locked myself out on the porch without my coat or house keys — please come right away",
            ]
        case (.fiftiesUp, .rushed):
            pool = [
                "Parked right out front with groceries and homemade food — come down before I get towed",
                "Driver dropped me early at the station and my bags are too heavy — meet me outside now",
                "Plumber finally arrived two hours early and won't wait more than five minutes — come out",
            ]
        case (.fiftiesUp, .frantic):
            pool = [
                "Power breaker tripped across half the house and the freezer is defrosting — come over now",
                "The dog bolted out the front gate toward the park — I need you outside helping me right now",
                "Flight check-in closes soon and I cannot find the printed booking folder — step out immediately",
            ]
        case (.fiftiesUp, .urgent):
            pool = [
                "The technician is at the house and needs your approval on the boiler switch right now",
                "I need your help sorting out an urgent bank verification call — please step outside now",
                "Delivery truck is blocking the driveway and needs your signature right this minute",
            ]
        case (.fiftiesUp, .worried):
            pool = [
                "Dog has been acting strange since getting into the pantry — could you step outside for a minute?",
                "Heard a loud thump in the attic and the lights flickered — I'm worried, can you talk quickly?",
                "Got an unexpected letter from the building office — I'm a bit anxious, step out for a sec?",
            ]
        }

        let seen = Set(previousMotivations.map { $0.trimmingCharacters(in: .whitespacesAndNewlines).lowercased() })
        if let fresh = pool.first(where: { !seen.contains($0.lowercased()) }) {
            return fresh
        }
        return pool[seen.count % pool.count]
    }
}

// MARK: - Simulated Offline Repository (Backed by SwiftData)

nonisolated final class SimulatedBackroomsRepository: BackroomsRepository, Sendable {
    private let preferences: any UserPreferencesStoreProtocol
    private let personaStore: any PersonaPersistenceStoreProtocol

    init(
        preferences: any UserPreferencesStoreProtocol,
        personaStore: any PersonaPersistenceStoreProtocol
    ) {
        self.preferences = preferences
        self.personaStore = personaStore
    }

    func saveTargetPhone(countryCode: String, nationalNumber: String) async throws -> String {
        let e164 = BackroomsPhoneFormatting.normalizeE164(countryCode: countryCode, nationalNumber: nationalNumber)
        preferences.backroomsCountryCode = countryCode
        preferences.backroomsPhoneNumber = nationalNumber
        preferences.backroomsCompletedSetup = true
        return e164
    }

    func fetchCallers() async throws -> [BackroomsCaller] {
        await MainActor.run {
            personaStore.seedIfNeeded(legacyCallers: preferences.loadLocalCallers())
        }
    }

    func saveCaller(_ caller: BackroomsCaller, isNew: Bool) async throws -> BackroomsCaller {
        await MainActor.run {
            _ = personaStore.upsertCaller(caller, isPendingSync: false)
        }
        return caller
    }

    func deleteCaller(id: String) async throws {
        await MainActor.run {
            _ = personaStore.deleteCaller(id: id)
        }
    }

    func fetchVoicePreviewAudio(
        voice: VoiceUrgency,
        gender: CallerGender,
        age: CallerAge,
        callerName: String? = nil,
        motivation: String? = nil
    ) async throws -> Data? {
        // Nil instructs VoicePreviewAudioService to run on-device simulated speech playback.
        nil
    }

    func suggestMotivation(
        gender: CallerGender,
        age: CallerAge,
        voice: VoiceUrgency,
        callerName: String? = nil,
        previousMotivations: [String] = [],
        city: String? = nil,
        includeLocalNews: Bool = true
    ) async throws -> MotivationSuggestionResult {
        _ = (callerName, includeLocalNews)
        let text = BackroomsFallbackMotivations.suggest(
            gender: gender,
            age: age,
            voice: voice,
            previousMotivations: previousMotivations
        )
        return MotivationSuggestionResult(motivation: text, city: city)
    }

    private static let simulatedCallerFromNumber = "+493012345678"

    func fetchCallerLineNumber() async -> String? {
        preferences.callerLinePhoneNumber = Self.simulatedCallerFromNumber
        return Self.simulatedCallerFromNumber
    }

    func scheduleExitCall(
        caller: BackroomsCaller,
        delaySeconds: Int,
        targetPhone: String
    ) async throws -> ExitCallScheduleResult {
        try? await Task.sleep(for: .milliseconds(120))
        preferences.callerLinePhoneNumber = Self.simulatedCallerFromNumber
        return ExitCallScheduleResult(
            callId: "sim-exit-\(UUID().uuidString.prefix(8))",
            callerFromNumber: Self.simulatedCallerFromNumber
        )
    }

    func cancelExitCall(callId: String) async throws {
        try? await Task.sleep(for: .milliseconds(80))
    }
}

// MARK: - Live FastAPI Repository

nonisolated final class RemoteBackroomsRepository: BackroomsRepository, Sendable {
    private let apiClient: any APIClientProtocol
    private let keychain: any KeychainStoreProtocol
    private let preferences: any UserPreferencesStoreProtocol

    init(
        apiClient: any APIClientProtocol,
        keychain: any KeychainStoreProtocol,
        preferences: any UserPreferencesStoreProtocol
    ) {
        self.apiClient = apiClient
        self.keychain = keychain
        self.preferences = preferences
    }

    private func ensureLiveSession() async throws {
        if let token = keychain.readAccessToken(), !token.isEmpty, !token.hasPrefix("sim_") {
            return
        }
        do {
            let dto = DevAuthRequestDTO(email: "backrooms@lifeline.local", name: "Backrooms Operator")
            let endpoint = try LifelineEndpoints.devAuth(dto)
            let response = try await apiClient.request(endpoint, responseType: AuthResponseDTO.self)
            keychain.saveAccessToken(response.accessToken)
            keychain.saveRefreshToken(response.refreshToken)
            preferences.saveCachedUser(DomainMappers.map(response).user)
            if let fromNumber = response.user.callerFromNumber, !fromNumber.isEmpty {
                preferences.callerLinePhoneNumber = fromNumber
            }
        } catch let error as NetworkError {
            throw error.toAppError()
        }
    }

    func saveTargetPhone(countryCode: String, nationalNumber: String) async throws -> String {
        let e164 = BackroomsPhoneFormatting.normalizeE164(countryCode: countryCode, nationalNumber: nationalNumber)
        preferences.backroomsCountryCode = countryCode
        preferences.backroomsPhoneNumber = nationalNumber
        preferences.backroomsCompletedSetup = true

        try await ensureLiveSession()
        do {
            let endpoint = try LifelineEndpoints.updateTargetPhone(
                DirectPhoneUpdateRequestDTO(phoneNumber: e164)
            )
            let userDTO = try await apiClient.request(endpoint, responseType: UserDTO.self)
            preferences.saveCachedUser(DomainMappers.map(userDTO))
            if let fromNumber = userDTO.callerFromNumber, !fromNumber.isEmpty {
                preferences.callerLinePhoneNumber = fromNumber
            }
            return userDTO.verifiedPhone ?? e164
        } catch let error as NetworkError {
            throw error.toAppError()
        }
    }

    func fetchCallers() async throws -> [BackroomsCaller] {
        try await ensureLiveSession()
        do {
            let dtos = try await apiClient.request(LifelineEndpoints.callers(), responseType: [CallerPersonaDTO].self)
            return dtos.map { $0.toDomain() }
        } catch let error as NetworkError {
            throw error.toAppError()
        }
    }

    func saveCaller(_ caller: BackroomsCaller, isNew: Bool) async throws -> BackroomsCaller {
        try await ensureLiveSession()
        let dto = CallerPersonaUpsertRequestDTO(
            name: caller.name,
            gender: caller.gender.rawValue,
            age: caller.age.rawValue,
            voice: caller.voice.rawValue,
            motivation: caller.motivation
        )
        do {
            let endpoint: Endpoint = isNew
                ? try LifelineEndpoints.createCaller(dto)
                : try LifelineEndpoints.updateCaller(id: caller.id, dto)
            let response = try await apiClient.request(endpoint, responseType: CallerPersonaDTO.self)
            return response.toDomain()
        } catch let error as NetworkError {
            // If an offline-created or locally-seeded persona isn't on the server yet, promote the edit to create.
            if !isNew, case .httpStatus(let code, _) = error, code == 404 {
                do {
                    let createEndpoint = try LifelineEndpoints.createCaller(dto)
                    let response = try await apiClient.request(createEndpoint, responseType: CallerPersonaDTO.self)
                    return response.toDomain()
                } catch let createError as NetworkError {
                    throw createError.toAppError()
                }
            }
            throw error.toAppError()
        }
    }

    func deleteCaller(id: String) async throws {
        try await ensureLiveSession()
        do {
            try await apiClient.requestVoid(LifelineEndpoints.deleteCaller(id: id))
        } catch let error as NetworkError {
            throw error.toAppError()
        }
    }

    func fetchVoicePreviewAudio(
        voice: VoiceUrgency,
        gender: CallerGender,
        age: CallerAge,
        callerName: String? = nil,
        motivation: String? = nil
    ) async throws -> Data? {
        try await ensureLiveSession()
        do {
            let trimmedName = callerName?.trimmingCharacters(in: .whitespacesAndNewlines)
            let trimmedMotivation = motivation?.trimmingCharacters(in: .whitespacesAndNewlines)
            let endpoint = try LifelineEndpoints.previewVoice(
                VoicePreviewRequestDTO(
                    voice: voice.rawValue,
                    gender: gender.rawValue,
                    age: age.rawValue,
                    language: preferences.defaultLanguage.rawValue,
                    callerName: (trimmedName?.isEmpty == false) ? trimmedName : nil,
                    motivation: (trimmedMotivation?.isEmpty == false) ? trimmedMotivation : nil
                )
            )
            let data = try await apiClient.requestData(endpoint)
            return data.isEmpty ? nil : data
        } catch let error as NetworkError {
            throw error.toAppError()
        }
    }

    private static func resolveLocalCity(explicitCity: String?) -> String {
        let trimmed = explicitCity?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        if !trimmed.isEmpty {
            return trimmed
        }
        let tzParts = TimeZone.current.identifier.split(separator: "/")
        if tzParts.count >= 2, let rawCity = tzParts.last {
            let formatted = rawCity.replacingOccurrences(of: "_", with: " ").trimmingCharacters(in: .whitespacesAndNewlines)
            if !formatted.isEmpty && formatted.lowercased() != "gmt" && formatted.lowercased() != "utc" {
                return formatted
            }
        }
        return "Berlin"
    }

    func suggestMotivation(
        gender: CallerGender,
        age: CallerAge,
        voice: VoiceUrgency,
        callerName: String? = nil,
        previousMotivations: [String] = [],
        city: String? = nil,
        includeLocalNews: Bool = true
    ) async throws -> MotivationSuggestionResult {
        try await ensureLiveSession()
        do {
            let trimmedName = callerName?.trimmingCharacters(in: .whitespacesAndNewlines)
            let cleanedPrevious = previousMotivations
                .map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }
                .filter { !$0.isEmpty }
            let resolvedCity = Self.resolveLocalCity(explicitCity: city)
            let endpoint = try LifelineEndpoints.suggestMotivation(
                MotivationSuggestRequestDTO(
                    gender: gender.rawValue,
                    age: age.rawValue,
                    voice: voice.rawValue,
                    callerName: (trimmedName?.isEmpty == false) ? trimmedName : nil,
                    language: preferences.defaultLanguage.rawValue,
                    previousMotivations: Array(cleanedPrevious.suffix(8)),
                    city: resolvedCity,
                    includeLocalNews: includeLocalNews
                )
            )
            let response = try await apiClient.request(endpoint, responseType: MotivationSuggestResponseDTO.self)
            let trimmed = response.motivation.trimmingCharacters(in: .whitespacesAndNewlines)
            if trimmed.isEmpty {
                let fallback = BackroomsFallbackMotivations.suggest(
                    gender: gender,
                    age: age,
                    voice: voice,
                    previousMotivations: previousMotivations
                )
                return MotivationSuggestionResult(motivation: fallback, city: resolvedCity)
            }
            let headline = response.newsHeadline?.trimmingCharacters(in: .whitespacesAndNewlines)
            let newsURL = response.newsUrl?.trimmingCharacters(in: .whitespacesAndNewlines)
            return MotivationSuggestionResult(
                motivation: trimmed,
                usedLocalNews: response.usedLocalNews ?? false,
                newsHeadline: (headline?.isEmpty == false) ? headline : nil,
                newsURL: (newsURL?.isEmpty == false) ? newsURL : nil,
                city: response.city ?? resolvedCity
            )
        } catch let error as NetworkError {
            throw error.toAppError()
        }
    }

    func fetchCallerLineNumber() async -> String? {
        do {
            try await ensureLiveSession()
            let userDTO = try await apiClient.request(LifelineEndpoints.me(), responseType: UserDTO.self)
            preferences.saveCachedUser(DomainMappers.map(userDTO))
            if let fromNumber = userDTO.callerFromNumber, !fromNumber.isEmpty {
                preferences.callerLinePhoneNumber = fromNumber
                return fromNumber
            }
        } catch {
            // Fall back to the last known caller line number when offline.
        }
        return preferences.callerLinePhoneNumber
    }

    func scheduleExitCall(
        caller: BackroomsCaller,
        delaySeconds: Int,
        targetPhone: String
    ) async throws -> ExitCallScheduleResult {
        try await ensureLiveSession()
        do {
            let dto = BackroomsCallCreateRequestDTO(
                callerId: caller.id,
                callerName: caller.name,
                gender: caller.gender.rawValue,
                age: caller.age.rawValue,
                voice: caller.voice.rawValue,
                motivation: caller.motivation,
                delaySeconds: delaySeconds,
                targetPhone: targetPhone,
                language: preferences.defaultLanguage.rawValue,
                city: "Berlin"
            )
            let endpoint = try LifelineEndpoints.createBackroomsCall(dto, idempotencyKey: UUID().uuidString)
            let response = try await apiClient.request(endpoint, responseType: CallDTO.self)
            if let fromNumber = response.callerFromNumber, !fromNumber.isEmpty {
                preferences.callerLinePhoneNumber = fromNumber
            }
            return ExitCallScheduleResult(
                callId: response.id,
                callerFromNumber: response.callerFromNumber ?? preferences.callerLinePhoneNumber
            )
        } catch let error as NetworkError {
            if case .httpStatus(let code, _) = error, code == 404 || code == 405 {
                return try await scheduleViaLegacyEscapeEndpoint(
                    caller: caller,
                    delaySeconds: delaySeconds
                )
            }
            throw error.toAppError()
        }
    }

    private func scheduleViaLegacyEscapeEndpoint(
        caller: BackroomsCaller,
        delaySeconds: Int
    ) async throws -> ExitCallScheduleResult {
        do {
            let legacyPersonaId = mapToLegacyPersonaId(caller)
            let legacyDTO = CreateEscapeCallRequestDTO(
                personaId: legacyPersonaId,
                scenarioId: "bad_date",
                language: preferences.defaultLanguage.rawValue,
                delaySeconds: min(max(0, delaySeconds), 900),
                city: "Berlin",
                context: "\(caller.name) (\(caller.voice.rawValue)): \(caller.motivation)"
            )
            let endpoint = try LifelineEndpoints.createEscapeCall(
                legacyDTO,
                idempotencyKey: UUID().uuidString
            )
            let response = try await apiClient.request(endpoint, responseType: CallDTO.self)
            if let fromNumber = response.callerFromNumber, !fromNumber.isEmpty {
                preferences.callerLinePhoneNumber = fromNumber
            }
            return ExitCallScheduleResult(
                callId: response.id,
                callerFromNumber: response.callerFromNumber ?? preferences.callerLinePhoneNumber
            )
        } catch let error as NetworkError {
            throw error.toAppError()
        }
    }

    private func mapToLegacyPersonaId(_ caller: BackroomsCaller) -> String {
        let lower = caller.name.lowercased()
        if lower.contains("mom") || caller.gender == .female {
            return "mom"
        }
        if lower.contains("delivery") || lower.contains("dave") || caller.voice == .rushed {
            return "courier"
        }
        return "boss"
    }

    func cancelExitCall(callId: String) async throws {
        try await ensureLiveSession()
        do {
            _ = try await apiClient.request(LifelineEndpoints.cancelCall(callId: callId), responseType: CallDTO.self)
        } catch let error as NetworkError {
            throw error.toAppError()
        }
    }
}

// MARK: - Runtime-Switchable Dynamic Repository (Simulated <-> Live FastAPI)

nonisolated final class DynamicBackroomsRepository: BackroomsRepository, Sendable {
    private let modeProvider: RepositoryModeProvider
    private let simulated: any BackroomsRepository
    private let remote: any BackroomsRepository

    init(
        modeProvider: RepositoryModeProvider,
        simulated: any BackroomsRepository,
        remote: any BackroomsRepository
    ) {
        self.modeProvider = modeProvider
        self.simulated = simulated
        self.remote = remote
    }

    private var active: any BackroomsRepository {
        modeProvider.currentMode == .live ? remote : simulated
    }

    func saveTargetPhone(countryCode: String, nationalNumber: String) async throws -> String {
        try await active.saveTargetPhone(countryCode: countryCode, nationalNumber: nationalNumber)
    }

    func fetchCallers() async throws -> [BackroomsCaller] {
        try await active.fetchCallers()
    }

    func saveCaller(_ caller: BackroomsCaller, isNew: Bool) async throws -> BackroomsCaller {
        try await active.saveCaller(caller, isNew: isNew)
    }

    func deleteCaller(id: String) async throws {
        try await active.deleteCaller(id: id)
    }

    func fetchVoicePreviewAudio(
        voice: VoiceUrgency,
        gender: CallerGender,
        age: CallerAge,
        callerName: String? = nil,
        motivation: String? = nil
    ) async throws -> Data? {
        try await active.fetchVoicePreviewAudio(
            voice: voice,
            gender: gender,
            age: age,
            callerName: callerName,
            motivation: motivation
        )
    }

    func suggestMotivation(
        gender: CallerGender,
        age: CallerAge,
        voice: VoiceUrgency,
        callerName: String? = nil,
        previousMotivations: [String] = [],
        city: String? = nil,
        includeLocalNews: Bool = true
    ) async throws -> MotivationSuggestionResult {
        try await active.suggestMotivation(
            gender: gender,
            age: age,
            voice: voice,
            callerName: callerName,
            previousMotivations: previousMotivations,
            city: city,
            includeLocalNews: includeLocalNews
        )
    }

    func fetchCallerLineNumber() async -> String? {
        await active.fetchCallerLineNumber()
    }

    func scheduleExitCall(
        caller: BackroomsCaller,
        delaySeconds: Int,
        targetPhone: String
    ) async throws -> ExitCallScheduleResult {
        try await active.scheduleExitCall(caller: caller, delaySeconds: delaySeconds, targetPhone: targetPhone)
    }

    func cancelExitCall(callId: String) async throws {
        try await active.cancelExitCall(callId: callId)
    }
}

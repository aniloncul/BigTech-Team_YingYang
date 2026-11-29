import Foundation

nonisolated final class RemoteAuthRepository: AuthRepository, Sendable {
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

    func authenticateWithGoogle(
        idToken: String?,
        authorizationCode: String?,
        codeVerifier: String?,
        redirectURI: String?
    ) async throws -> AuthSession {
        do {
            let dto = GoogleAuthRequestDTO(
                idToken: idToken,
                authorizationCode: authorizationCode,
                codeVerifier: codeVerifier,
                redirectURI: redirectURI
            )
            let endpoint = try LifelineEndpoints.googleAuth(dto)
            let response = try await apiClient.request(endpoint, responseType: AuthResponseDTO.self)
            let session = DomainMappers.map(response)
            keychain.saveAccessToken(session.accessToken)
            keychain.saveRefreshToken(session.refreshToken)
            preferences.saveCachedUser(session.user)
            return session
        } catch let error as NetworkError {
            throw error.toAppError()
        }
    }

    func authenticateDeveloperDemo(email: String?, name: String?) async throws -> AuthSession {
        do {
            let dto = DevAuthRequestDTO(email: email, name: name)
            let endpoint = try LifelineEndpoints.devAuth(dto)
            let response = try await apiClient.request(endpoint, responseType: AuthResponseDTO.self)
            let session = DomainMappers.map(response)
            keychain.saveAccessToken(session.accessToken)
            keychain.saveRefreshToken(session.refreshToken)
            preferences.saveCachedUser(session.user)
            return session
        } catch let error as NetworkError {
            throw error.toAppError()
        }
    }

    func refreshSession() async throws -> AuthSession {
        guard let refreshToken = keychain.readRefreshToken(), !refreshToken.isEmpty else {
            throw AppError.unauthorized
        }
        guard let user = try await currentUser() else {
            throw AppError.unauthorized
        }
        return AuthSession(
            accessToken: keychain.readAccessToken() ?? "",
            refreshToken: refreshToken,
            user: user
        )
    }

    func currentUser() async throws -> User? {
        guard keychain.readAccessToken() != nil else {
            return nil
        }
        do {
            let dto = try await apiClient.request(LifelineEndpoints.me(), responseType: UserDTO.self)
            let user = DomainMappers.map(dto)
            preferences.saveCachedUser(user)
            return user
        } catch let error as NetworkError {
            if case .unauthorized = error {
                keychain.clearTokens()
                preferences.saveCachedUser(nil)
                return nil
            }
            if let cached = preferences.loadCachedUser() {
                return cached
            }
            throw error.toAppError()
        }
    }

    func logout() async {
        keychain.clearTokens()
        preferences.saveCachedUser(nil)
    }

    func deleteAccount() async throws {
        do {
            try await apiClient.requestVoid(LifelineEndpoints.deleteAccount())
            keychain.clearTokens()
            preferences.resetAll()
        } catch let error as NetworkError {
            throw error.toAppError()
        }
    }
}

nonisolated final class RemotePhoneRepository: PhoneRepository, Sendable {
    private let apiClient: any APIClientProtocol
    private let preferences: any UserPreferencesStoreProtocol

    init(apiClient: any APIClientProtocol, preferences: any UserPreferencesStoreProtocol) {
        self.apiClient = apiClient
        self.preferences = preferences
    }

    func startVerification(phone: GermanPhoneNumber) async throws -> PhoneVerificationChallenge {
        do {
            let endpoint = try LifelineEndpoints.phoneVerifyStart(PhoneVerifyStartRequestDTO(e164: phone.e164))
            let dto = try await apiClient.request(endpoint, responseType: PhoneVerifyStartDTO.self)
            return DomainMappers.map(dto, fallbackE164: phone.e164)
        } catch let error as NetworkError {
            throw error.toAppError()
        }
    }

    func checkVerification(requestId: String, code: String) async throws -> User {
        do {
            let endpoint = try LifelineEndpoints.phoneVerifyCheck(
                PhoneVerifyCheckRequestDTO(requestId: requestId, code: code)
            )
            let dto = try await apiClient.request(endpoint, responseType: PhoneVerifyCheckDTO.self)
            guard dto.verified else {
                throw AppError.validation("Verification code did not match. Please try again.")
            }
            let user: User
            if let userDTO = dto.user {
                user = DomainMappers.map(userDTO)
            } else {
                let meDTO = try await apiClient.request(LifelineEndpoints.me(), responseType: UserDTO.self)
                user = DomainMappers.map(meDTO)
            }
            preferences.saveCachedUser(user)
            return user
        } catch let error as NetworkError {
            throw error.toAppError()
        }
    }
}

nonisolated final class RemoteCatalogRepository: CatalogRepository, Sendable {
    private let apiClient: any APIClientProtocol

    init(apiClient: any APIClientProtocol) {
        self.apiClient = apiClient
    }

    func fetchPersonas() async throws -> [Persona] {
        do {
            let dtos = try await apiClient.request(LifelineEndpoints.personas(), responseType: [PersonaDTO].self)
            return dtos.map(DomainMappers.map)
        } catch let error as NetworkError {
            throw error.toAppError()
        }
    }

    func fetchScenarios() async throws -> [EscapeScenario] {
        do {
            let dtos = try await apiClient.request(LifelineEndpoints.scenarios(), responseType: [ScenarioDTO].self)
            return dtos.map(DomainMappers.map)
        } catch let error as NetworkError {
            throw error.toAppError()
        }
    }
}

nonisolated final class RemoteCallRepository: CallRepository, Sendable {
    private let apiClient: any APIClientProtocol
    private let sseClient: any SSEClientProtocol

    init(apiClient: any APIClientProtocol, sseClient: any SSEClientProtocol) {
        self.apiClient = apiClient
        self.sseClient = sseClient
    }

    func triggerEscapeCall(configuration: EscapeCallConfiguration) async throws -> EscapeCall {
        do {
            let requestDTO = CreateEscapeCallRequestDTO(
                personaId: configuration.personaId,
                scenarioId: configuration.scenarioId,
                language: configuration.language.rawValue,
                delaySeconds: configuration.delaySeconds,
                city: configuration.city,
                context: configuration.contextNote
            )
            let endpoint = try LifelineEndpoints.createEscapeCall(
                requestDTO,
                idempotencyKey: UUID().uuidString
            )
            let dto = try await apiClient.request(endpoint, responseType: CallDTO.self)
            return DomainMappers.map(dto)
        } catch let error as NetworkError {
            throw error.toAppError()
        }
    }

    func cancelCall(callId: String) async throws -> EscapeCall {
        do {
            let dto = try await apiClient.request(
                LifelineEndpoints.cancelCall(callId: callId),
                responseType: CallDTO.self
            )
            return DomainMappers.map(dto)
        } catch let error as NetworkError {
            throw error.toAppError()
        }
    }

    func fetchCalls() async throws -> [EscapeCall] {
        do {
            let dtos = try await apiClient.request(LifelineEndpoints.calls(), responseType: [CallDTO].self)
            return dtos.map { DomainMappers.map($0) }
        } catch let error as NetworkError {
            throw error.toAppError()
        }
    }

    func fetchCallDetail(callId: String) async throws -> EscapeCall {
        do {
            let dto = try await apiClient.request(
                LifelineEndpoints.callDetail(callId: callId),
                responseType: CallDTO.self
            )
            let transcript = try? await fetchTranscript(callId: callId)
            return DomainMappers.map(dto, turns: transcript?.turns ?? [])
        } catch let error as NetworkError {
            throw error.toAppError()
        }
    }

    func fetchTranscript(callId: String) async throws -> TranscriptResult {
        do {
            let dto = try await apiClient.request(
                LifelineEndpoints.callTranscript(callId: callId),
                responseType: TranscriptResponseDTO.self
            )
            return DomainMappers.map(dto)
        } catch let error as NetworkError {
            if case .httpStatus(403, _) = error {
                return TranscriptResult(callId: callId, stored: false, turns: [])
            }
            throw error.toAppError()
        }
    }

    func fetchLatencyInsights() async throws -> LatencyInsights {
        do {
            let dto = try await apiClient.request(
                LifelineEndpoints.latencyInsights(),
                responseType: LatencyInsightsDTO.self
            )
            return DomainMappers.map(dto)
        } catch let error as NetworkError {
            throw error.toAppError()
        }
    }

    func streamCallEvents(callId: String) -> AsyncThrowingStream<CallStreamEvent, Error> {
        AsyncThrowingStream { continuation in
            let task = Task {
                let baseURL = await apiClient.currentBaseURL()
                let endpoint = LifelineEndpoints.callEvents(callId: callId)
                let stream = sseClient.stream(
                    endpoint: endpoint,
                    baseURL: baseURL,
                    eventType: CallStreamEventDTO.self
                )
                do {
                    for try await dto in stream {
                        continuation.yield(DomainMappers.map(dto))
                    }
                    continuation.finish()
                } catch {
                    continuation.finish(throwing: error)
                }
            }
            continuation.onTermination = { _ in
                task.cancel()
            }
        }
    }
}

nonisolated final class RemoteConsentRepository: ConsentRepository, Sendable {
    private let apiClient: any APIClientProtocol
    private let preferences: any UserPreferencesStoreProtocol

    init(apiClient: any APIClientProtocol, preferences: any UserPreferencesStoreProtocol) {
        self.apiClient = apiClient
        self.preferences = preferences
    }

    func updateConsent(type: ConsentType, granted: Bool) async throws -> PrivacyConsent {
        do {
            let endpoint = try LifelineEndpoints.updateConsent(
                UpdateConsentRequestDTO(type: type.rawValue, granted: granted)
            )
            let dto = try await apiClient.request(endpoint, responseType: ConsentResponseDTO.self)
            let consent = DomainMappers.map(dto)
            if type == .transcriptStorage {
                preferences.transcriptConsentGranted = consent.granted
                if var cached = preferences.loadCachedUser() {
                    cached = User(
                        id: cached.id,
                        email: cached.email,
                        displayName: cached.displayName,
                        verifiedPhone: cached.verifiedPhone,
                        defaultLanguage: cached.defaultLanguage,
                        transcriptStorageConsent: consent.granted,
                        createdAt: cached.createdAt
                    )
                    preferences.saveCachedUser(cached)
                }
            }
            return consent
        } catch let error as NetworkError {
            throw error.toAppError()
        }
    }
}

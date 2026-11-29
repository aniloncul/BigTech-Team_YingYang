import Foundation

nonisolated final class RepositoryModeProvider: @unchecked Sendable {
    private let lock = NSLock()
    private var mode: BackendMode

    init(initialMode: BackendMode) {
        self.mode = initialMode
    }

    var currentMode: BackendMode {
        lock.lock()
        defer { lock.unlock() }
        return mode
    }

    func setMode(_ newMode: BackendMode) {
        lock.lock()
        defer { lock.unlock() }
        mode = newMode
    }
}

nonisolated final class DynamicAuthRepository: AuthRepository, Sendable {
    private let modeProvider: RepositoryModeProvider
    private let simulated: any AuthRepository
    private let remote: any AuthRepository

    init(modeProvider: RepositoryModeProvider, simulated: any AuthRepository, remote: any AuthRepository) {
        self.modeProvider = modeProvider
        self.simulated = simulated
        self.remote = remote
    }

    private var active: any AuthRepository {
        modeProvider.currentMode == .simulated ? simulated : remote
    }

    func authenticateWithGoogle(
        idToken: String?,
        authorizationCode: String?,
        codeVerifier: String?,
        redirectURI: String?
    ) async throws -> AuthSession {
        try await active.authenticateWithGoogle(
            idToken: idToken,
            authorizationCode: authorizationCode,
            codeVerifier: codeVerifier,
            redirectURI: redirectURI
        )
    }

    func authenticateDeveloperDemo(email: String?, name: String?) async throws -> AuthSession {
        try await active.authenticateDeveloperDemo(email: email, name: name)
    }

    func refreshSession() async throws -> AuthSession {
        try await active.refreshSession()
    }

    func currentUser() async throws -> User? {
        try await active.currentUser()
    }

    func logout() async {
        await active.logout()
    }

    func deleteAccount() async throws {
        try await active.deleteAccount()
    }
}

nonisolated final class DynamicPhoneRepository: PhoneRepository, Sendable {
    private let modeProvider: RepositoryModeProvider
    private let simulated: any PhoneRepository
    private let remote: any PhoneRepository

    init(modeProvider: RepositoryModeProvider, simulated: any PhoneRepository, remote: any PhoneRepository) {
        self.modeProvider = modeProvider
        self.simulated = simulated
        self.remote = remote
    }

    private var active: any PhoneRepository {
        modeProvider.currentMode == .simulated ? simulated : remote
    }

    func startVerification(phone: GermanPhoneNumber) async throws -> PhoneVerificationChallenge {
        try await active.startVerification(phone: phone)
    }

    func checkVerification(requestId: String, code: String) async throws -> User {
        try await active.checkVerification(requestId: requestId, code: code)
    }
}

nonisolated final class DynamicCatalogRepository: CatalogRepository, Sendable {
    private let modeProvider: RepositoryModeProvider
    private let simulated: any CatalogRepository
    private let remote: any CatalogRepository

    init(modeProvider: RepositoryModeProvider, simulated: any CatalogRepository, remote: any CatalogRepository) {
        self.modeProvider = modeProvider
        self.simulated = simulated
        self.remote = remote
    }

    private var active: any CatalogRepository {
        modeProvider.currentMode == .simulated ? simulated : remote
    }

    func fetchPersonas() async throws -> [Persona] {
        try await active.fetchPersonas()
    }

    func fetchScenarios() async throws -> [EscapeScenario] {
        try await active.fetchScenarios()
    }
}

nonisolated final class DynamicCallRepository: CallRepository, Sendable {
    private let modeProvider: RepositoryModeProvider
    private let simulated: any CallRepository
    private let remote: any CallRepository

    init(modeProvider: RepositoryModeProvider, simulated: any CallRepository, remote: any CallRepository) {
        self.modeProvider = modeProvider
        self.simulated = simulated
        self.remote = remote
    }

    private var active: any CallRepository {
        modeProvider.currentMode == .simulated ? simulated : remote
    }

    func triggerEscapeCall(configuration: EscapeCallConfiguration) async throws -> EscapeCall {
        try await active.triggerEscapeCall(configuration: configuration)
    }

    func cancelCall(callId: String) async throws -> EscapeCall {
        try await active.cancelCall(callId: callId)
    }

    func fetchCalls() async throws -> [EscapeCall] {
        try await active.fetchCalls()
    }

    func fetchCallDetail(callId: String) async throws -> EscapeCall {
        try await active.fetchCallDetail(callId: callId)
    }

    func fetchTranscript(callId: String) async throws -> TranscriptResult {
        try await active.fetchTranscript(callId: callId)
    }

    func fetchLatencyInsights() async throws -> LatencyInsights {
        try await active.fetchLatencyInsights()
    }

    func streamCallEvents(callId: String) -> AsyncThrowingStream<CallStreamEvent, Error> {
        active.streamCallEvents(callId: callId)
    }
}

nonisolated final class DynamicConsentRepository: ConsentRepository, Sendable {
    private let modeProvider: RepositoryModeProvider
    private let simulated: any ConsentRepository
    private let remote: any ConsentRepository

    init(modeProvider: RepositoryModeProvider, simulated: any ConsentRepository, remote: any ConsentRepository) {
        self.modeProvider = modeProvider
        self.simulated = simulated
        self.remote = remote
    }

    private var active: any ConsentRepository {
        modeProvider.currentMode == .simulated ? simulated : remote
    }

    func updateConsent(type: ConsentType, granted: Bool) async throws -> PrivacyConsent {
        try await active.updateConsent(type: type, granted: granted)
    }
}

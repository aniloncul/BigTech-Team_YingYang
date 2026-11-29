import Foundation
import Observation
import SwiftData

@MainActor
@Observable
final class AppContainer {
    var environment: AppEnvironment

    let modelContainer: ModelContainer
    let personaStore: any PersonaPersistenceStoreProtocol
    let keychainStore: KeychainStore
    let preferencesStore: UserPreferencesStore
    let loggerService: LoggerService
    let hapticsService: HapticsService
    let notificationService: NotificationService
    let googleAuthService: GoogleAuthService
    let voicePreviewService: VoicePreviewAudioService
    let callerContactSyncService: CallerContactSyncService
    let apiClient: DefaultAPIClient
    let sseClient: SSEClient

    private let modeProvider: RepositoryModeProvider
    private let mockStore: MockSimulationStore

    let authRepository: any AuthRepository
    let phoneRepository: any PhoneRepository
    let catalogRepository: any CatalogRepository
    let callRepository: any CallRepository
    let consentRepository: any ConsentRepository
    let backroomsRepository: any BackroomsRepository

    let authenticateWithGoogleUseCase: AuthenticateWithGoogleUseCase
    let verifyGermanPhoneUseCase: VerifyGermanPhoneUseCase
    let triggerEscapeCallUseCase: TriggerEscapeCallUseCase
    let streamActiveCallUseCase: StreamActiveCallUseCase
    let updatePrivacyConsentUseCase: UpdatePrivacyConsentUseCase

    let backroomsStore: BackroomsSessionStore

    init(modelContainer: ModelContainer? = nil) {
        let keychain = KeychainStore()
        let preferences = UserPreferencesStore()
        let savedMode = BackendMode(rawValue: preferences.backendModeRaw) ?? .live
        let initialEnvironment = AppEnvironment(
            mode: savedMode,
            liveBaseURLString: preferences.liveBaseURLString,
            googleClientID: AppEnvironment.defaultSimulated.googleClientID,
            googleRedirectURI: AppEnvironment.defaultSimulated.googleRedirectURI
        )

        let logger = LoggerService()
        let resolvedModelContainer = modelContainer ?? PersonaSwiftDataStore.makeModelContainer()
        let personaStore = PersonaSwiftDataStore(
            modelContainer: resolvedModelContainer,
            preferences: preferences,
            logger: logger
        )
        let apiClient = DefaultAPIClient(
            baseURL: initialEnvironment.liveBaseURL,
            keychain: keychain,
            logger: logger
        )
        let sseClient = SSEClient(keychain: keychain, logger: logger)
        let modeProvider = RepositoryModeProvider(initialMode: initialEnvironment.mode)
        let mockStore = MockSimulationStore(keychain: keychain, preferences: preferences)
        let haptics = HapticsService()
        let voicePreview = VoicePreviewAudioService()
        let callerContactSync = CallerContactSyncService(preferences: preferences, logger: logger)

        let remoteAuth = RemoteAuthRepository(apiClient: apiClient, keychain: keychain, preferences: preferences)
        let remotePhone = RemotePhoneRepository(apiClient: apiClient, preferences: preferences)
        let remoteCatalog = RemoteCatalogRepository(apiClient: apiClient)
        let remoteCall = RemoteCallRepository(apiClient: apiClient, sseClient: sseClient)
        let remoteConsent = RemoteConsentRepository(apiClient: apiClient, preferences: preferences)
        let remoteBackrooms = RemoteBackroomsRepository(
            apiClient: apiClient,
            keychain: keychain,
            preferences: preferences
        )

        let mockAuth = MockAuthRepository(store: mockStore)
        let mockPhone = MockPhoneRepository(store: mockStore)
        let mockCatalog = MockCatalogRepository(store: mockStore)
        let mockCall = MockCallRepository(store: mockStore, preferences: preferences)
        let mockConsent = MockConsentRepository(store: mockStore)
        let simBackrooms = SimulatedBackroomsRepository(
            preferences: preferences,
            personaStore: personaStore
        )

        let authRepo = DynamicAuthRepository(modeProvider: modeProvider, simulated: mockAuth, remote: remoteAuth)
        let phoneRepo = DynamicPhoneRepository(modeProvider: modeProvider, simulated: mockPhone, remote: remotePhone)
        let catalogRepo = DynamicCatalogRepository(modeProvider: modeProvider, simulated: mockCatalog, remote: remoteCatalog)
        let callRepo = DynamicCallRepository(modeProvider: modeProvider, simulated: mockCall, remote: remoteCall)
        let consentRepo = DynamicConsentRepository(modeProvider: modeProvider, simulated: mockConsent, remote: remoteConsent)
        let backroomsRepo = DynamicBackroomsRepository(
            modeProvider: modeProvider,
            simulated: simBackrooms,
            remote: remoteBackrooms
        )

        self.environment = initialEnvironment
        self.modelContainer = resolvedModelContainer
        self.personaStore = personaStore
        self.keychainStore = keychain
        self.preferencesStore = preferences
        self.loggerService = logger
        self.hapticsService = haptics
        self.notificationService = NotificationService(logger: logger)
        self.googleAuthService = GoogleAuthService()
        self.voicePreviewService = voicePreview
        self.callerContactSyncService = callerContactSync
        self.apiClient = apiClient
        self.sseClient = sseClient
        self.modeProvider = modeProvider
        self.mockStore = mockStore

        self.authRepository = authRepo
        self.phoneRepository = phoneRepo
        self.catalogRepository = catalogRepo
        self.callRepository = callRepo
        self.consentRepository = consentRepo
        self.backroomsRepository = backroomsRepo

        self.authenticateWithGoogleUseCase = AuthenticateWithGoogleUseCase(repository: authRepo)
        self.verifyGermanPhoneUseCase = VerifyGermanPhoneUseCase(repository: phoneRepo)
        self.triggerEscapeCallUseCase = TriggerEscapeCallUseCase(repository: callRepo)
        self.streamActiveCallUseCase = StreamActiveCallUseCase(repository: callRepo)
        self.updatePrivacyConsentUseCase = UpdatePrivacyConsentUseCase(repository: consentRepo)

        self.backroomsStore = BackroomsSessionStore(
            repository: backroomsRepo,
            personaStore: personaStore,
            preferences: preferences,
            voicePreviewService: voicePreview,
            callerContactSyncService: callerContactSync,
            haptics: haptics,
            logger: logger
        )
    }

    func updateBackendEnvironment(mode: BackendMode, baseURLString: String) async {
        let normalizedURL = AppEnvironment.normalizeBaseURLString(baseURLString)
        let previousMode = environment.mode
        let previousURL = environment.liveBaseURLString
        environment.mode = mode
        environment.liveBaseURLString = normalizedURL
        preferencesStore.backendModeRaw = mode.rawValue
        preferencesStore.liveBaseURLString = normalizedURL
        modeProvider.setMode(mode)
        await apiClient.updateBaseURL(environment.liveBaseURL)
        if previousMode != mode || previousURL != normalizedURL {
            preferencesStore.callerLinePhoneNumber = nil
            let currentToken = keychainStore.readAccessToken() ?? ""
            if mode == .live && (currentToken.hasPrefix("sim_") || previousURL != normalizedURL) {
                keychainStore.clearTokens()
                preferencesStore.saveCachedUser(nil)
            }
        }
        await backroomsStore.refreshCallers()
        _ = await backroomsStore.refreshCallerLineNumber()
        loggerService.info("Backend mode updated to \(mode.rawValue) (\(normalizedURL))")
    }

    func checkBackendHealth() async throws -> HealthzResponseDTO {
        do {
            return try await apiClient.request(LifelineEndpoints.healthz(), responseType: HealthzResponseDTO.self)
        } catch let error as NetworkError {
            throw error.toAppError()
        }
    }

    func hasLiveAccessToken() -> Bool {
        guard let token = keychainStore.readAccessToken(), !token.isEmpty else {
            return false
        }
        return !token.hasPrefix("sim_")
    }

    // MARK: - Backrooms 6-Screen ViewModel Factories

    func makePhoneSetupViewModel() -> PhoneSetupViewModel {
        PhoneSetupViewModel(store: backroomsStore)
    }

    func makePersonaLibraryViewModel() -> PersonaLibraryViewModel {
        PersonaLibraryViewModel(store: backroomsStore)
    }

    func makeCallerEditorViewModel(existing: BackroomsCaller?) -> CallerEditorViewModel {
        CallerEditorViewModel(store: backroomsStore, existing: existing)
    }

    func makeScheduleCallViewModel(caller: BackroomsCaller, levelLabel: String) -> ScheduleCallViewModel {
        ScheduleCallViewModel(store: backroomsStore, caller: caller, levelLabel: levelLabel)
    }

    func makeActiveCountdownViewModel(call: ScheduledExitCall) -> ActiveCountdownViewModel {
        ActiveCountdownViewModel(store: backroomsStore, call: call)
    }

    func makeSettingsViewModel() -> SettingsViewModel {
        SettingsViewModel(
            store: backroomsStore,
            initialEnvironment: environment,
            onUpdateBackendEnvironment: { [weak self] mode, urlString in
                await self?.updateBackendEnvironment(mode: mode, baseURLString: urlString)
            },
            onCheckBackendHealth: { [weak self] in
                guard let self else {
                    throw AppError.network("App container unavailable")
                }
                return try await self.checkBackendHealth()
            }
        )
    }

    // MARK: - Legacy ViewModel Factories (kept for module compatibility)

    func makeOnboardingViewModel() -> OnboardingViewModel {
        OnboardingViewModel(
            updateConsentUseCase: updatePrivacyConsentUseCase,
            preferences: preferencesStore
        )
    }

    func makeAuthViewModel() -> AuthViewModel {
        AuthViewModel(
            authUseCase: authenticateWithGoogleUseCase,
            googleAuthService: googleAuthService,
            environment: { [weak self] in
                self?.environment ?? .defaultSimulated
            },
            onUpdateBackendEnvironment: { [weak self] mode, urlString in
                await self?.updateBackendEnvironment(mode: mode, baseURLString: urlString)
            },
            haptics: hapticsService
        )
    }

    func makePhoneVerificationViewModel() -> PhoneVerificationViewModel {
        PhoneVerificationViewModel(
            verifyUseCase: verifyGermanPhoneUseCase,
            initialEnvironment: environment,
            onUpdateBackendEnvironment: { [weak self] mode, urlString in
                await self?.updateBackendEnvironment(mode: mode, baseURLString: urlString)
            },
            hasLiveSession: { [weak self] in
                self?.hasLiveAccessToken() ?? false
            },
            haptics: hapticsService
        )
    }

    func makeHomeViewModel() -> HomeViewModel {
        HomeViewModel(
            catalogRepository: catalogRepository,
            callRepository: callRepository,
            triggerEscapeCallUseCase: triggerEscapeCallUseCase,
            preferences: preferencesStore,
            haptics: hapticsService
        )
    }

    func makeEscapeCallViewModel() -> EscapeCallViewModel {
        EscapeCallViewModel(
            catalogRepository: catalogRepository,
            triggerEscapeCallUseCase: triggerEscapeCallUseCase,
            notificationService: notificationService,
            preferences: preferencesStore,
            haptics: hapticsService
        )
    }

    func makeActiveCallViewModel(call: EscapeCall) -> ActiveCallViewModel {
        ActiveCallViewModel(
            initialCall: call,
            streamUseCase: streamActiveCallUseCase,
            triggerUseCase: triggerEscapeCallUseCase,
            notificationService: notificationService,
            haptics: hapticsService
        )
    }

    func makePersonasViewModel() -> PersonasViewModel {
        PersonasViewModel(
            catalogRepository: catalogRepository,
            preferences: preferencesStore,
            haptics: hapticsService
        )
    }

    func makeCallHistoryViewModel() -> CallHistoryViewModel {
        CallHistoryViewModel(callRepository: callRepository)
    }
}

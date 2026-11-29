import Foundation

nonisolated protocol UserPreferencesStoreProtocol: AnyObject, Sendable {
    var hasCompletedOnboarding: Bool { get set }
    var backendModeRaw: String { get set }
    var liveBaseURLString: String { get set }
    var defaultLanguage: VoiceLanguage { get set }
    var defaultPersonaId: String { get set }
    var defaultScenarioId: String { get set }
    var transcriptConsentGranted: Bool { get set }
    var backroomsCountryCode: String { get set }
    var backroomsPhoneNumber: String { get set }
    var backroomsCompletedSetup: Bool { get set }
    var hasSeededSwiftDataPersonas: Bool { get set }
    var callerIDSyncEnabled: Bool { get set }
    var callerLinePhoneNumber: String? { get set }
    var callerContactIdentifier: String? { get set }
    var lastSyncedCallerName: String? { get set }
    func saveLocalCallers(_ callers: [BackroomsCaller])
    func loadLocalCallers() -> [BackroomsCaller]?
    func clearLegacyLocalCallers()
    func saveCachedUser(_ user: User?)
    func loadCachedUser() -> User?
    func resetAll()
}

nonisolated final class UserPreferencesStore: UserPreferencesStoreProtocol, @unchecked Sendable {
    private let defaults: UserDefaults

    private enum Keys {
        static let onboardingCompleted = "lifeline.onboarding_completed"
        static let backendMode = "lifeline.backend_mode"
        static let liveBaseURL = "lifeline.live_base_url"
        static let defaultLanguage = "lifeline.default_language"
        static let defaultPersonaId = "lifeline.default_persona_id"
        static let defaultScenarioId = "lifeline.default_scenario_id"
        static let transcriptConsent = "lifeline.transcript_consent"
        static let cachedUser = "lifeline.cached_user"
        static let backroomsCountryCode = "backrooms.country_code"
        static let backroomsPhoneNumber = "backrooms.phone_number"
        static let backroomsCompletedSetup = "backrooms.completed_setup"
        static let backroomsCallers = "backrooms.local_callers"
        static let hasSeededSwiftDataPersonas = "backrooms.swiftdata_personas_seeded"
        static let callerIDSyncEnabled = "backrooms.caller_id_sync_enabled"
        static let callerLinePhoneNumber = "backrooms.caller_line_phone_number"
        static let callerContactIdentifier = "backrooms.caller_contact_identifier"
        static let lastSyncedCallerName = "backrooms.last_synced_caller_name"
    }

    init(defaults: UserDefaults = .standard) {
        self.defaults = defaults
    }

    var hasCompletedOnboarding: Bool {
        get { defaults.bool(forKey: Keys.onboardingCompleted) }
        set { defaults.set(newValue, forKey: Keys.onboardingCompleted) }
    }

    var backendModeRaw: String {
        get { defaults.string(forKey: Keys.backendMode) ?? "live" }
        set { defaults.set(newValue, forKey: Keys.backendMode) }
    }

    var liveBaseURLString: String {
        get {
            let stored = defaults.string(forKey: Keys.liveBaseURL)?
                .trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
            if stored.isEmpty {
                return AppEnvironment.defaultLiveBaseURLString
            }
            if AppEnvironment.isPhysicalDevice && AppEnvironment.isLoopbackURL(stored) {
                return AppEnvironment.defaultLiveBaseURLString
            }
            return stored
        }
        set { defaults.set(AppEnvironment.normalizeBaseURLString(newValue), forKey: Keys.liveBaseURL) }
    }

    var defaultLanguage: VoiceLanguage {
        get {
            guard let raw = defaults.string(forKey: Keys.defaultLanguage),
                  let lang = VoiceLanguage(rawValue: raw) else {
                return .en
            }
            return lang
        }
        set { defaults.set(newValue.rawValue, forKey: Keys.defaultLanguage) }
    }

    var defaultPersonaId: String {
        get { defaults.string(forKey: Keys.defaultPersonaId) ?? "boss" }
        set { defaults.set(newValue, forKey: Keys.defaultPersonaId) }
    }

    var defaultScenarioId: String {
        get { defaults.string(forKey: Keys.defaultScenarioId) ?? "boring_meeting" }
        set { defaults.set(newValue, forKey: Keys.defaultScenarioId) }
    }

    var transcriptConsentGranted: Bool {
        get { defaults.bool(forKey: Keys.transcriptConsent) }
        set { defaults.set(newValue, forKey: Keys.transcriptConsent) }
    }

    var backroomsCountryCode: String {
        get { defaults.string(forKey: Keys.backroomsCountryCode) ?? "+49" }
        set { defaults.set(newValue, forKey: Keys.backroomsCountryCode) }
    }

    var backroomsPhoneNumber: String {
        get { defaults.string(forKey: Keys.backroomsPhoneNumber) ?? "" }
        set { defaults.set(newValue, forKey: Keys.backroomsPhoneNumber) }
    }

    var backroomsCompletedSetup: Bool {
        get { defaults.bool(forKey: Keys.backroomsCompletedSetup) }
        set { defaults.set(newValue, forKey: Keys.backroomsCompletedSetup) }
    }

    var hasSeededSwiftDataPersonas: Bool {
        get { defaults.bool(forKey: Keys.hasSeededSwiftDataPersonas) }
        set { defaults.set(newValue, forKey: Keys.hasSeededSwiftDataPersonas) }
    }

    var callerIDSyncEnabled: Bool {
        get { defaults.object(forKey: Keys.callerIDSyncEnabled) as? Bool ?? true }
        set { defaults.set(newValue, forKey: Keys.callerIDSyncEnabled) }
    }

    var callerLinePhoneNumber: String? {
        get { defaults.string(forKey: Keys.callerLinePhoneNumber) }
        set {
            if let value = newValue?.trimmingCharacters(in: .whitespacesAndNewlines), !value.isEmpty {
                defaults.set(value, forKey: Keys.callerLinePhoneNumber)
            } else {
                defaults.removeObject(forKey: Keys.callerLinePhoneNumber)
            }
        }
    }

    var callerContactIdentifier: String? {
        get { defaults.string(forKey: Keys.callerContactIdentifier) }
        set {
            if let value = newValue, !value.isEmpty {
                defaults.set(value, forKey: Keys.callerContactIdentifier)
            } else {
                defaults.removeObject(forKey: Keys.callerContactIdentifier)
            }
        }
    }

    var lastSyncedCallerName: String? {
        get { defaults.string(forKey: Keys.lastSyncedCallerName) }
        set {
            if let value = newValue, !value.isEmpty {
                defaults.set(value, forKey: Keys.lastSyncedCallerName)
            } else {
                defaults.removeObject(forKey: Keys.lastSyncedCallerName)
            }
        }
    }

    func saveLocalCallers(_ callers: [BackroomsCaller]) {
        if let data = try? JSONEncoder().encode(callers) {
            defaults.set(data, forKey: Keys.backroomsCallers)
        }
    }

    func loadLocalCallers() -> [BackroomsCaller]? {
        guard let data = defaults.data(forKey: Keys.backroomsCallers) else {
            return nil
        }
        return try? JSONDecoder().decode([BackroomsCaller].self, from: data)
    }

    func clearLegacyLocalCallers() {
        defaults.removeObject(forKey: Keys.backroomsCallers)
    }

    func saveCachedUser(_ user: User?) {
        guard let user else {
            defaults.removeObject(forKey: Keys.cachedUser)
            return
        }
        if let data = try? JSONEncoder().encode(user) {
            defaults.set(data, forKey: Keys.cachedUser)
        }
    }

    func loadCachedUser() -> User? {
        guard let data = defaults.data(forKey: Keys.cachedUser) else {
            return nil
        }
        return try? JSONDecoder().decode(User.self, from: data)
    }

    func resetAll() {
        let keys = [
            Keys.onboardingCompleted,
            Keys.defaultLanguage,
            Keys.defaultPersonaId,
            Keys.defaultScenarioId,
            Keys.transcriptConsent,
            Keys.cachedUser
        ]
        for key in keys {
            defaults.removeObject(forKey: key)
        }
    }
}

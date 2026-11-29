import Foundation
import Observation

@MainActor
@Observable
final class SettingsViewModel {
    var draft: BackroomsSettingsDraft
    var isSavingNumber: Bool = false
    var isUpdatingCallerID: Bool = false
    var callerIDFeedbackMessage: String?
    var callerIDFeedbackIsSuccess: Bool = true

    var backendMode: BackendMode
    var backendBaseURLString: String
    var isUpdatingBackend: Bool = false
    var backendStatusMessage: String?
    var backendStatusTone: BackroomsAlertStrip.Tone = .exit

    private let store: BackroomsSessionStore
    private let onUpdateBackendEnvironment: @MainActor (BackendMode, String) async -> Void
    private let onCheckBackendHealth: @MainActor () async throws -> HealthzResponseDTO

    init(
        store: BackroomsSessionStore,
        initialEnvironment: AppEnvironment = .defaultSimulated,
        onUpdateBackendEnvironment: @escaping @MainActor (BackendMode, String) async -> Void = { _, _ in },
        onCheckBackendHealth: @escaping @MainActor () async throws -> HealthzResponseDTO = {
            HealthzResponseDTO(status: "ok", env: "simulated", mode: "fake", providers: nil)
        }
    ) {
        self.store = store
        self.draft = BackroomsSettingsDraft(
            countryCode: store.countryCode,
            phoneNumber: store.phoneNumber
        )
        self.backendMode = initialEnvironment.mode
        self.backendBaseURLString = initialEnvironment.liveBaseURLString
        self.onUpdateBackendEnvironment = onUpdateBackendEnvironment
        self.onCheckBackendHealth = onCheckBackendHealth
    }

    var canSaveNumber: Bool {
        draft.isValid && !isSavingNumber
    }

    var showsDeviceLoopbackWarning: Bool {
        AppEnvironment.isPhysicalDevice
            && backendMode == .live
            && AppEnvironment.isLoopbackURL(backendBaseURLString)
    }

    var isCallerIDSyncEnabled: Bool {
        store.isCallerIDSyncEnabled
    }

    var callerIDAuthState: CallerContactAuthorizationState {
        store.callerIDAuthorizationState
    }

    var callerIDBadgeLabel: String {
        isCallerIDSyncEnabled ? callerIDAuthState.badgeLabel : "OFF"
    }

    var callerLineDisplay: String {
        store.callerLinePhoneNumber ?? "FETCHES ON FIRST CALL"
    }

    var savedContactDisplay: String {
        store.lastSyncedCallerName?.uppercased() ?? "NOT CREATED YET"
    }

    var hasManagedCallerContact: Bool {
        store.hasManagedCallerContact
    }

    var systemSettingsURL: URL? {
        BackroomsSessionStore.systemSettingsURL
    }

    func reloadDraft() {
        draft = BackroomsSettingsDraft(
            countryCode: store.countryCode,
            phoneNumber: store.phoneNumber
        )
        store.refreshCallerIDStatus()
    }

    func refreshCallerIDState() async {
        store.refreshCallerIDStatus()
        _ = await store.refreshCallerLineNumber()
    }

    func selectBackendMode(_ mode: BackendMode) async {
        guard !isUpdatingBackend else { return }
        backendMode = mode
        isUpdatingBackend = true
        backendStatusMessage = nil
        defer { isUpdatingBackend = false }

        let normalized = AppEnvironment.normalizeBaseURLString(backendBaseURLString)
        backendBaseURLString = normalized
        await onUpdateBackendEnvironment(mode, normalized)

        if mode == .simulated {
            backendStatusTone = .accent
            backendStatusMessage = "Switched to offline Simulated mode."
        } else {
            await verifyLiveBackendHealth()
        }
    }

    func applyBackendURL() async {
        guard !isUpdatingBackend else { return }
        let normalized = AppEnvironment.normalizeBaseURLString(backendBaseURLString)
        guard let parsed = URL(string: normalized), let host = parsed.host, !host.isEmpty else {
            backendStatusTone = .danger
            backendStatusMessage = "Enter a valid URL (e.g. https://your-tunnel.trycloudflare.com or http://192.168.1.10:8000)."
            return
        }

        backendMode = .live
        backendBaseURLString = normalized
        isUpdatingBackend = true
        backendStatusMessage = nil
        defer { isUpdatingBackend = false }

        await onUpdateBackendEnvironment(.live, normalized)
        await verifyLiveBackendHealth()
    }

    private func verifyLiveBackendHealth() async {
        do {
            let health = try await onCheckBackendHealth()
            let line = await store.refreshCallerLineNumber()
            let vonageState = health.providers?["vonage"]?.uppercased() ?? (health.mode?.uppercased() ?? "OK")
            if let line, !line.isEmpty {
                backendStatusTone = .exit
                backendStatusMessage = "CONNECTED · VONAGE \(vonageState) · LINE \(line)"
            } else {
                backendStatusTone = .exit
                backendStatusMessage = "CONNECTED · SERVER \(health.status.uppercased()) · VONAGE \(vonageState)"
            }
        } catch {
            backendStatusTone = .danger
            backendStatusMessage = "Could not reach \(backendBaseURLString): \(error.localizedDescription)"
        }
    }

    func setCallerIDSyncEnabled(_ enabled: Bool) async {
        guard !isUpdatingCallerID else { return }
        isUpdatingCallerID = true
        callerIDFeedbackMessage = nil
        defer { isUpdatingCallerID = false }

        await store.setCallerIDSyncEnabled(enabled)
        if enabled {
            if store.callerIDAuthorizationState.canWriteManagedContact {
                callerIDFeedbackIsSuccess = true
                callerIDFeedbackMessage = "Incoming calls will display the selected persona's name."
            } else if store.callerIDAuthorizationState == .denied || store.callerIDAuthorizationState == .restricted {
                callerIDFeedbackIsSuccess = false
                callerIDFeedbackMessage = "Contacts access is disabled in iOS Settings."
            }
        } else {
            callerIDFeedbackIsSuccess = true
            callerIDFeedbackMessage = "Caller ID contact sync paused."
        }
    }

    func requestContactsPermission() async {
        guard !isUpdatingCallerID else { return }
        isUpdatingCallerID = true
        callerIDFeedbackMessage = nil
        defer { isUpdatingCallerID = false }

        let state = await store.requestCallerIDPermission()
        if state.canWriteManagedContact {
            callerIDFeedbackIsSuccess = true
            if let synced = store.lastSyncedCallerName {
                callerIDFeedbackMessage = "Contacts connected. Caller line synced as \"\(synced)\"."
            } else {
                callerIDFeedbackMessage = "Contacts connected. Persona name will sync on your next call."
            }
        } else {
            callerIDFeedbackIsSuccess = false
            callerIDFeedbackMessage = "Enable Contacts access in iOS Settings to show persona names on calls."
        }
    }

    func removeManagedCallerContact() async {
        guard !isUpdatingCallerID else { return }
        isUpdatingCallerID = true
        callerIDFeedbackMessage = nil
        defer { isUpdatingCallerID = false }

        let removed = await store.removeManagedCallerContact()
        callerIDFeedbackIsSuccess = removed
        callerIDFeedbackMessage = removed
            ? "Managed caller contact removed from Contacts."
            : "Could not remove contact. Check iOS Contacts permission."
    }

    func savePhoneNumber(onSaved: () -> Void) async {
        guard draft.isValid else { return }
        isSavingNumber = true
        defer { isSavingNumber = false }

        do {
            try await store.savePhoneSetup(countryCode: draft.countryCode, phoneNumber: draft.phoneNumber)
        } catch {
            store.completeLocalPhoneSetup(countryCode: draft.countryCode, phoneNumber: draft.phoneNumber)
        }
        onSaved()
    }
}

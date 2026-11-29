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

    private let store: BackroomsSessionStore

    init(store: BackroomsSessionStore) {
        self.store = store
        self.draft = BackroomsSettingsDraft(
            countryCode: store.countryCode,
            phoneNumber: store.phoneNumber
        )
    }

    var canSaveNumber: Bool {
        draft.isValid && !isSavingNumber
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
        if store.callerLinePhoneNumber == nil {
            _ = await store.refreshCallerLineNumber()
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

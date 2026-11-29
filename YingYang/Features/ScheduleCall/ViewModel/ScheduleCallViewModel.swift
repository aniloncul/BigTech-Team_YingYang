import Foundation
import Observation

@MainActor
@Observable
final class ScheduleCallViewModel {
    let caller: BackroomsCaller
    let levelLabel: String
    var selection: ScheduleDelaySelection = .preset(.tenSeconds)
    var customMinutes: Int = 2
    var customSeconds: Int = 0
    var isTriggering: Bool = false
    var errorMessage: String?

    private let store: BackroomsSessionStore

    init(store: BackroomsSessionStore, caller: BackroomsCaller, levelLabel: String) {
        self.store = store
        self.caller = caller
        self.levelLabel = levelLabel
    }

    func selectPreset(_ preset: CallDelayPreset) {
        errorMessage = nil
        selection = .preset(preset)
    }

    func selectCustom() {
        errorMessage = nil
        syncCustomSelection()
    }

    func adjustCustomMinutes(by delta: Int) {
        customMinutes = max(0, min(60, customMinutes + delta))
        if customMinutes == 0 && customSeconds < 10 {
            customSeconds = 15
        }
        if customMinutes == 60 {
            customSeconds = 0
        }
        syncCustomSelection()
    }

    func adjustCustomSeconds(by delta: Int) {
        if customMinutes == 60 && delta > 0 { return }
        var total = customMinutes * 60 + customSeconds + delta
        total = max(10, min(3600, total))
        customMinutes = total / 60
        customSeconds = total % 60
        syncCustomSelection()
    }

    private func syncCustomSelection() {
        let total = max(10, min(3600, customMinutes * 60 + customSeconds))
        selection = .custom(seconds: total)
    }

    var isCallerIDSyncEnabled: Bool {
        store.isCallerIDSyncEnabled
    }

    var callerIDAuthorizationState: CallerContactAuthorizationState {
        store.callerIDAuthorizationState
    }

    var systemSettingsURL: URL? {
        BackroomsSessionStore.systemSettingsURL
    }

    var callerIDStatusLabel: String {
        guard isCallerIDSyncEnabled else {
            return "OFF · NUMBER ONLY"
        }
        switch callerIDAuthorizationState {
        case .authorized, .limited:
            return "SHOWS AS \(caller.name.uppercased())"
        case .notDetermined:
            return "SYNCS \(caller.name.uppercased()) ON CALL"
        case .denied, .restricted:
            return "CONTACTS ACCESS DENIED"
        }
    }

    func refreshCallerIDStatus() {
        store.refreshCallerIDStatus()
    }

    func toggleCallerIDSync() async {
        await store.setCallerIDSyncEnabled(!store.isCallerIDSyncEnabled)
    }

    func triggerExitCall(onDismissSheet: @escaping () -> Void) async {
        guard !isTriggering else { return }
        isTriggering = true
        errorMessage = nil
        let delay = selection.totalSeconds

        do {
            let prepared = try await store.requestExitCall(caller: caller, delaySeconds: delay)
            isTriggering = false
            onDismissSheet()
            let sessionStore = store
            let targetCaller = caller
            Task { @MainActor in
                // Allow the bottom sheet dismissal transition to complete before presenting fullScreenCover.
                try? await Task.sleep(for: .milliseconds(320))
                sessionStore.presentArmedExitCall(
                    callId: prepared.callId,
                    caller: targetCaller,
                    delaySeconds: delay,
                    callerIDDisplayName: prepared.syncedCallerName
                )
            }
        } catch {
            isTriggering = false
            errorMessage = error.localizedDescription
        }
    }
}

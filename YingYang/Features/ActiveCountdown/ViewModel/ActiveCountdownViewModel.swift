import Foundation
import Observation

@MainActor
@Observable
final class ActiveCountdownViewModel {
    let call: ScheduledExitCall
    var isAborting: Bool = false
    private var didScheduleAutoDismiss: Bool = false

    private let store: BackroomsSessionStore

    init(store: BackroomsSessionStore, call: ScheduledExitCall) {
        self.store = store
        self.call = call
    }

    var callerDisplayName: String {
        call.caller.name.uppercased()
    }

    var syncedCallerIDName: String? {
        call.callerIDDisplayName
    }

    func snapshot(at date: Date) -> CountdownSnapshot {
        CountdownSnapshot.make(call: call, at: date)
    }

    func abortCall() async {
        guard !isAborting else { return }
        isAborting = true
        await store.abortActiveExitCall()
        isAborting = false
    }

    func handleCountdownZeroIfNeeded() {
        guard !didScheduleAutoDismiss else { return }
        didScheduleAutoDismiss = true
        Task { @MainActor [weak self] in
            try? await Task.sleep(for: .milliseconds(1500))
            self?.store.finishActiveExitCall()
        }
    }
}

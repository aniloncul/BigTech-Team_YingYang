import Foundation
import Observation

@MainActor
@Observable
final class PersonaLibraryViewModel {
    private let store: BackroomsSessionStore

    init(store: BackroomsSessionStore) {
        self.store = store
    }

    var rowItems: [PersonaLibraryRowItem] {
        _ = store.personaStateVersion
        return store.callers.enumerated().map { index, caller in
            PersonaLibraryRowItem(
                id: caller.id,
                levelLabel: store.levelLabel(for: index),
                caller: caller
            )
        }
    }

    var isSyncing: Bool {
        store.isSyncingCallers
    }

    var nextNewCallerLevelLabel: String {
        store.levelLabel(for: store.callers.count)
    }

    func levelLabel(for caller: BackroomsCaller) -> String {
        store.levelLabel(for: caller)
    }

    func loadCallers() async {
        await store.refreshCallers()
    }

    func deleteCaller(_ caller: BackroomsCaller) async {
        await store.deleteCaller(caller)
    }
}

import SwiftUI

private struct ScheduleSelection: Identifiable {
    let caller: BackroomsCaller
    let levelLabel: String
    var id: String { caller.id }
}

private enum LibraryDestination: Hashable {
    case createCaller
    case editCaller(BackroomsCaller)
    case settings
}

struct PersonaLibraryNavigationView: View {
    let makeLibraryViewModel: () -> PersonaLibraryViewModel
    let makeCallerEditorViewModel: (BackroomsCaller?) -> CallerEditorViewModel
    let makeScheduleCallViewModel: (BackroomsCaller, String) -> ScheduleCallViewModel
    let makeSettingsViewModel: () -> SettingsViewModel

    @State private var path = NavigationPath()
    @State private var selectedForSchedule: ScheduleSelection?

    var body: some View {
        NavigationStack(path: $path) {
            PersonaLibraryView(
                viewModel: makeLibraryViewModel(),
                onSelectCallerForSchedule: { caller, levelLabel in
                    selectedForSchedule = ScheduleSelection(caller: caller, levelLabel: levelLabel)
                },
                onCreateCaller: {
                    path.append(LibraryDestination.createCaller)
                },
                onEditCaller: { caller in
                    path.append(LibraryDestination.editCaller(caller))
                },
                onOpenSettings: {
                    path.append(LibraryDestination.settings)
                }
            )
            .navigationDestination(for: LibraryDestination.self) { destination in
                switch destination {
                case .createCaller:
                    CallerEditorNavigationView(
                        viewModel: makeCallerEditorViewModel(nil)
                    )
                case .editCaller(let caller):
                    CallerEditorNavigationView(
                        viewModel: makeCallerEditorViewModel(caller)
                    )
                case .settings:
                    SettingsNavigationView(
                        makeViewModel: makeSettingsViewModel
                    )
                }
            }
            .sheet(item: $selectedForSchedule) { selection in
                ScheduleCallPresentationView(
                    viewModel: makeScheduleCallViewModel(selection.caller, selection.levelLabel)
                )
            }
        }
    }
}

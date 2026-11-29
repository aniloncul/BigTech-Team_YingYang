import Observation
import SwiftUI

enum AppRoutePhase: Equatable {
    case phoneSetup
    case personaLibrary
}

@MainActor
@Observable
final class AppRouter {
    var phase: AppRoutePhase

    private let container: AppContainer

    init(container: AppContainer) {
        self.container = container
        self.phase = container.backroomsStore.hasCompletedSetup ? .personaLibrary : .phoneSetup
    }

    func completePhoneSetup() {
        phase = .personaLibrary
    }
}

struct AppRouterView: View {
    let container: AppContainer
    let themeProvider: ThemeProvider
    @State var router: AppRouter

    var body: some View {
        @Bindable var store = container.backroomsStore

        Group {
            switch router.phase {
            case .phoneSetup:
                PhoneSetupCoordinatorView(
                    makeViewModel: { container.makePhoneSetupViewModel() },
                    onCompleted: { router.completePhoneSetup() }
                )

            case .personaLibrary:
                PersonaLibraryNavigationView(
                    makeLibraryViewModel: { container.makePersonaLibraryViewModel() },
                    makeCallerEditorViewModel: { existing in
                        container.makeCallerEditorViewModel(existing: existing)
                    },
                    makeScheduleCallViewModel: { caller, levelLabel in
                        container.makeScheduleCallViewModel(caller: caller, levelLabel: levelLabel)
                    },
                    makeSettingsViewModel: { container.makeSettingsViewModel() }
                )
            }
        }
        .fullScreenCover(item: $store.activeExitCall) { call in
            ActiveCountdownCoverView(
                viewModel: container.makeActiveCountdownViewModel(call: call)
            )
            .environment(\.theme, themeProvider.currentTheme)
            .preferredColorScheme(.dark)
        }
    }
}

import SwiftUI

struct HomeNavigationView: View {
    let makeHomeViewModel: () -> HomeViewModel
    let makeEscapeCallViewModel: () -> EscapeCallViewModel
    let onCallTriggered: (EscapeCall) -> Void

    @State private var isShowingComposer = false

    var body: some View {
        NavigationStack {
            HomeView(
                viewModel: makeHomeViewModel(),
                onOpenComposer: { isShowingComposer = true },
                onCallTriggered: onCallTriggered
            )
            .navigationDestination(isPresented: $isShowingComposer) {
                EscapeCallNavigationView(
                    makeViewModel: makeEscapeCallViewModel,
                    onCallTriggered: { call in
                        isShowingComposer = false
                        onCallTriggered(call)
                    }
                )
            }
        }
    }
}

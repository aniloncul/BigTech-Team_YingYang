import SwiftUI

struct EscapeCallNavigationView: View {
    let makeViewModel: () -> EscapeCallViewModel
    let onCallTriggered: (EscapeCall) -> Void

    var body: some View {
        EscapeCallComposerView(
            viewModel: makeViewModel(),
            onCallTriggered: onCallTriggered
        )
    }
}

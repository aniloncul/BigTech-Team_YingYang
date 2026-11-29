import SwiftUI

struct ActiveCallSheetView: View {
    let call: EscapeCall
    let makeViewModel: (EscapeCall) -> ActiveCallViewModel
    let onDismiss: () -> Void

    var body: some View {
        NavigationStack {
            ActiveCallView(
                viewModel: makeViewModel(call),
                onDismiss: onDismiss
            )
        }
    }
}

import SwiftUI

struct PhoneSetupCoordinatorView: View {
    let makeViewModel: () -> PhoneSetupViewModel
    let onCompleted: () -> Void

    var body: some View {
        NavigationStack {
            PhoneSetupView(
                viewModel: makeViewModel(),
                onCompleted: onCompleted
            )
        }
    }
}

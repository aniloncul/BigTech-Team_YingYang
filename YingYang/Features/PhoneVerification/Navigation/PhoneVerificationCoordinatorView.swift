import SwiftUI

struct PhoneVerificationCoordinatorView: View {
    let makeViewModel: () -> PhoneVerificationViewModel
    let onVerified: (User) -> Void
    let onRequireReauth: () -> Void

    var body: some View {
        NavigationStack {
            PhoneVerificationView(
                viewModel: makeViewModel(),
                onVerified: onVerified,
                onRequireReauth: onRequireReauth
            )
        }
    }
}

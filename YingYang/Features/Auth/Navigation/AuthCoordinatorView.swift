import SwiftUI

struct AuthCoordinatorView: View {
    let makeViewModel: () -> AuthViewModel
    let onAuthenticated: (User) -> Void

    var body: some View {
        NavigationStack {
            AuthView(
                viewModel: makeViewModel(),
                onAuthenticated: onAuthenticated
            )
        }
    }
}

import SwiftUI

struct OnboardingCoordinatorView: View {
    let makeViewModel: () -> OnboardingViewModel
    let onCompleted: () -> Void

    var body: some View {
        NavigationStack {
            OnboardingView(
                viewModel: makeViewModel(),
                onCompleted: onCompleted
            )
        }
    }
}

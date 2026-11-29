import SwiftUI

struct ActiveCountdownCoverView: View {
    let viewModel: ActiveCountdownViewModel

    var body: some View {
        ActiveCountdownView(viewModel: viewModel)
    }
}

import SwiftUI

struct CallHistoryNavigationView: View {
    let makeViewModel: () -> CallHistoryViewModel

    var body: some View {
        NavigationStack {
            CallHistoryListView(viewModel: makeViewModel())
                .navigationDestination(for: String.self) { callId in
                    CallDetailView(callId: callId, viewModel: makeViewModel())
                }
        }
    }
}

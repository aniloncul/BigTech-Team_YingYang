import SwiftUI

struct PersonasNavigationView: View {
    let makeViewModel: () -> PersonasViewModel

    var body: some View {
        NavigationStack {
            PersonasListView(viewModel: makeViewModel())
        }
    }
}

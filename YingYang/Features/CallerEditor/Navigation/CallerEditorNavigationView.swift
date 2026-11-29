import SwiftUI

struct CallerEditorNavigationView: View {
    let viewModel: CallerEditorViewModel

    var body: some View {
        CallerEditorView(viewModel: viewModel)
    }
}

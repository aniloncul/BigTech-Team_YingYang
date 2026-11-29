import SwiftUI

struct SettingsNavigationView: View {
    let makeViewModel: () -> SettingsViewModel

    var body: some View {
        SettingsView(viewModel: makeViewModel())
    }
}

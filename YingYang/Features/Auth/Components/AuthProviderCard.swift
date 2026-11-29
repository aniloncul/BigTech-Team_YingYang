import SwiftUI

struct AuthProviderCard: View {
    @Environment(\.theme) private var theme
    let backendMode: BackendMode

    var body: some View {
        DSCard(style: .elevated) {
            HStack {
                StatusPill(
                    text: backendMode == .simulated ? "Simulated Mode" : "Live EU API",
                    icon: .shield,
                    tone: backendMode == .simulated ? .warning : .active
                )
                Spacer()
            }

            Text(AppBrand.current.workingName)
                .font(theme.typography.heroTitle)
                .foregroundStyle(theme.colors.textPrimary)

            Text(AppBrand.current.tagline)
                .font(theme.typography.sectionTitle)
                .foregroundStyle(theme.colors.accentInfo)

            Text("Sign in with Google to bind your verified German (+49) mobile number and manage GDPR preferences.")
                .font(theme.typography.body)
                .foregroundStyle(theme.colors.textSecondary)
        }
    }
}

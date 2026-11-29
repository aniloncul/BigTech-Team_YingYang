import SwiftUI

struct VerificationStepHeader: View {
    @Environment(\.theme) private var theme
    let title: String
    let subtitle: String
    let badgeText: String

    var body: some View {
        DSCard(style: .elevated) {
            StatusPill(text: badgeText, icon: .phone, tone: .active)

            Text(title)
                .font(theme.typography.screenTitle)
                .foregroundStyle(theme.colors.textPrimary)

            Text(subtitle)
                .font(theme.typography.body)
                .foregroundStyle(theme.colors.textSecondary)
        }
    }
}

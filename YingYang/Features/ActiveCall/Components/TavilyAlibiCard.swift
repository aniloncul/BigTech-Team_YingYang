import SwiftUI

struct TavilyAlibiCard: View {
    @Environment(\.theme) private var theme
    let alibi: GroundedAlibi

    var body: some View {
        DSCard(style: .elevated) {
            HStack {
                StatusPill(text: alibi.sourceLabel, icon: .sparkle, tone: .active)
                Spacer()
                if let city = alibi.city {
                    StatusPill(text: city, tone: .neutral)
                }
            }

            Text(alibi.headline)
                .font(theme.typography.sectionTitle)
                .foregroundStyle(theme.colors.textPrimary)

            Text(alibi.summary)
                .font(theme.typography.body)
                .foregroundStyle(theme.colors.textSecondary)
        }
    }
}

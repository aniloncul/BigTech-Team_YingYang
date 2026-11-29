import SwiftUI

struct DSListRow<Trailing: View>: View {
    @Environment(\.theme) private var theme

    let icon: AppIcon
    let title: String
    var subtitle: String? = nil
    @ViewBuilder let trailing: () -> Trailing

    init(
        icon: AppIcon,
        title: String,
        subtitle: String? = nil,
        @ViewBuilder trailing: @escaping () -> Trailing = { EmptyView() }
    ) {
        self.icon = icon
        self.title = title
        self.subtitle = subtitle
        self.trailing = trailing
    }

    var body: some View {
        HStack(spacing: theme.spacing.sm) {
            Image(systemName: icon.systemName)
                .foregroundStyle(theme.colors.accentInfo)
                .frame(width: 24)

            VStack(alignment: .leading, spacing: theme.spacing.xxs) {
                Text(title)
                    .font(theme.typography.cardTitle)
                    .foregroundStyle(theme.colors.textPrimary)
                if let subtitle {
                    Text(subtitle)
                        .font(theme.typography.caption)
                        .foregroundStyle(theme.colors.textSecondary)
                }
            }

            Spacer()

            trailing()
        }
        .padding(.vertical, theme.spacing.xs)
    }
}

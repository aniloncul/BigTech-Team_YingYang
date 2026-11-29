import SwiftUI

nonisolated enum DSCardStyle: Sendable {
    case elevated
    case outlined
    case subtle
}

struct DSCard<Content: View>: View {
    @Environment(\.theme) private var theme

    var style: DSCardStyle = .elevated
    @ViewBuilder let content: () -> Content

    var body: some View {
        VStack(alignment: .leading, spacing: theme.spacing.sm) {
            content()
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(theme.spacing.md)
        .background(backgroundColor)
        .overlay(
            RoundedRectangle(cornerRadius: theme.radii.md, style: .continuous)
                .stroke(theme.colors.borderSubtle, lineWidth: style == .outlined ? 1 : 0.5)
        )
        .clipShape(RoundedRectangle(cornerRadius: theme.radii.md, style: .continuous))
        .shadow(
            color: style == .elevated ? theme.shadows.cardColor : theme.colors.bgPrimary.opacity(0),
            radius: style == .elevated ? theme.shadows.cardRadius : 0,
            y: style == .elevated ? theme.shadows.cardY : 0
        )
    }

    private var backgroundColor: Color {
        switch style {
        case .elevated: theme.colors.surfaceElevated
        case .outlined: theme.colors.bgSecondary
        case .subtle: theme.colors.surfaceSubtle
        }
    }
}

struct DSSectionHeader: View {
    @Environment(\.theme) private var theme

    let title: String
    var subtitle: String? = nil

    var body: some View {
        VStack(alignment: .leading, spacing: theme.spacing.xxs) {
            Text(title)
                .font(theme.typography.sectionTitle)
                .foregroundStyle(theme.colors.textPrimary)
            if let subtitle {
                Text(subtitle)
                    .font(theme.typography.caption)
                    .foregroundStyle(theme.colors.textSecondary)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

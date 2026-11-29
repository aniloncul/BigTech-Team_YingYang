import SwiftUI

struct DSBanner: View {
    @Environment(\.theme) private var theme

    let title: String
    let message: String
    var icon: AppIcon = .shield
    var tone: DSStatusTone = .active

    var body: some View {
        HStack(alignment: .top, spacing: theme.spacing.sm) {
            Image(systemName: icon.systemName)
                .foregroundStyle(tintColor)
                .padding(.top, theme.spacing.xxs)

            VStack(alignment: .leading, spacing: theme.spacing.xxs) {
                Text(title)
                    .font(theme.typography.cardTitle)
                    .foregroundStyle(theme.colors.textPrimary)
                Text(message)
                    .font(theme.typography.caption)
                    .foregroundStyle(theme.colors.textSecondary)
            }
            Spacer()
        }
        .padding(theme.spacing.md)
        .background(tintColor.opacity(0.10))
        .overlay(
            RoundedRectangle(cornerRadius: theme.radii.md, style: .continuous)
                .stroke(tintColor.opacity(0.35), lineWidth: 1)
        )
        .clipShape(RoundedRectangle(cornerRadius: theme.radii.md, style: .continuous))
    }

    private var tintColor: Color {
        switch tone {
        case .neutral: theme.colors.textSecondary
        case .active: theme.colors.accentInfo
        case .success: theme.colors.statusSuccess
        case .warning: theme.colors.statusWarning
        case .danger: theme.colors.statusDanger
        }
    }
}

struct ErrorBanner: View {
    let message: String
    var retryTitle: String? = nil
    var onRetry: (() -> Void)? = nil

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            DSBanner(
                title: "Action Required",
                message: message,
                icon: .warning,
                tone: .danger
            )
            if let retryTitle, let onRetry {
                DSButton(title: retryTitle, emphasis: .outline, size: .compact, action: onRetry)
            }
        }
    }
}

struct EmptyStateView: View {
    @Environment(\.theme) private var theme

    let icon: AppIcon
    let title: String
    let message: String
    var actionTitle: String? = nil
    var action: (() -> Void)? = nil

    var body: some View {
        DSCard(style: .outlined) {
            VStack(spacing: theme.spacing.sm) {
                Image(systemName: icon.systemName)
                    .font(theme.typography.heroTitle)
                    .foregroundStyle(theme.colors.accentInfo)
                Text(title)
                    .font(theme.typography.sectionTitle)
                    .foregroundStyle(theme.colors.textPrimary)
                Text(message)
                    .font(theme.typography.caption)
                    .foregroundStyle(theme.colors.textSecondary)
                    .multilineTextAlignment(.center)
                if let actionTitle, let action {
                    DSButton(title: actionTitle, emphasis: .secondary, size: .compact, action: action)
                }
            }
            .frame(maxWidth: .infinity)
            .padding(.vertical, theme.spacing.md)
        }
    }
}

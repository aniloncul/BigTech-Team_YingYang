import SwiftUI

nonisolated enum DSStatusTone: Sendable {
    case neutral
    case active
    case success
    case warning
    case danger
}

struct StatusPill: View {
    @Environment(\.theme) private var theme

    let text: String
    var icon: AppIcon? = nil
    var tone: DSStatusTone = .neutral

    var body: some View {
        HStack(spacing: theme.spacing.xxs) {
            if let icon {
                Image(systemName: icon.systemName)
            }
            Text(text)
        }
        .font(theme.typography.caption)
        .foregroundStyle(tintColor)
        .padding(.horizontal, theme.spacing.sm)
        .padding(.vertical, theme.spacing.xxs)
        .background(tintColor.opacity(0.14))
        .clipShape(Capsule())
    }

    private var tintColor: Color {
        switch tone {
        case .neutral: theme.colors.textSecondary
        case .active: theme.colors.statusActive
        case .success: theme.colors.statusSuccess
        case .warning: theme.colors.statusWarning
        case .danger: theme.colors.statusDanger
        }
    }
}

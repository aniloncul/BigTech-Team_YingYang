import SwiftUI

nonisolated enum DSButtonEmphasis: Sendable {
    case primary
    case secondary
    case outline
    case ghost
    case danger
}

nonisolated enum DSButtonSize: Sendable {
    case compact
    case regular
    case hero
}

struct DSButton: View {
    @Environment(\.theme) private var theme

    let title: String
    var icon: AppIcon? = nil
    var emphasis: DSButtonEmphasis = .primary
    var size: DSButtonSize = .regular
    var isLoading: Bool = false
    var isDisabled: Bool = false
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            HStack(spacing: theme.spacing.xs) {
                if isLoading {
                    ProgressView()
                        .tint(foregroundColor)
                } else if let icon {
                    Image(systemName: icon.systemName)
                }
                Text(title)
                    .font(size == .hero ? theme.typography.sectionTitle : theme.typography.bodyEmphasis)
            }
            .frame(maxWidth: size == .compact ? nil : .infinity)
            .padding(.horizontal, theme.spacing.md)
            .padding(.vertical, verticalPadding)
            .foregroundStyle(foregroundColor)
            .background(backgroundView)
            .overlay(borderOverlay)
            .clipShape(RoundedRectangle(cornerRadius: cornerRadius, style: .continuous))
            .opacity(isDisabled ? 0.48 : 1.0)
        }
        .buttonStyle(.plain)
        .disabled(isDisabled || isLoading)
    }

    private var verticalPadding: CGFloat {
        switch size {
        case .compact: theme.spacing.xs
        case .regular: theme.spacing.sm
        case .hero: theme.spacing.md
        }
    }

    private var cornerRadius: CGFloat {
        size == .hero ? theme.radii.lg : theme.radii.md
    }

    private var foregroundColor: Color {
        switch emphasis {
        case .primary, .danger: theme.colors.textOnAccent
        case .secondary: theme.colors.textPrimary
        case .outline, .ghost: theme.colors.accentInfo
        }
    }

    @ViewBuilder
    private var backgroundView: some View {
        switch emphasis {
        case .primary:
            theme.colors.actionPrimary
        case .secondary:
            theme.colors.actionSecondary
        case .outline, .ghost:
            theme.colors.bgPrimary.opacity(0.001)
        case .danger:
            theme.colors.statusDanger
        }
    }

    @ViewBuilder
    private var borderOverlay: some View {
        if emphasis == .outline {
            RoundedRectangle(cornerRadius: cornerRadius, style: .continuous)
                .stroke(theme.colors.borderSubtle, lineWidth: 1)
        }
    }
}

struct RescueTriggerButton: View {
    @Environment(\.theme) private var theme

    let title: String
    let subtitle: String
    var isLoading: Bool = false
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            HStack(spacing: theme.spacing.md) {
                ZStack {
                    Circle()
                        .fill(theme.colors.textOnAccent.opacity(0.18))
                        .frame(width: 52, height: 52)
                    if isLoading {
                        ProgressView()
                            .tint(theme.colors.textOnAccent)
                    } else {
                        Image(systemName: AppIcon.rescue.systemName)
                            .font(theme.typography.screenTitle)
                            .foregroundStyle(theme.colors.textOnAccent)
                    }
                }

                VStack(alignment: .leading, spacing: theme.spacing.xxs) {
                    Text(title)
                        .font(theme.typography.sectionTitle)
                        .foregroundStyle(theme.colors.textOnAccent)
                    Text(subtitle)
                        .font(theme.typography.caption)
                        .foregroundStyle(theme.colors.textOnAccent.opacity(0.85))
                }

                Spacer()

                Image(systemName: AppIcon.chevronRight.systemName)
                    .foregroundStyle(theme.colors.textOnAccent.opacity(0.9))
            }
            .padding(theme.spacing.lg)
            .background(theme.colors.actionPrimary)
            .clipShape(RoundedRectangle(cornerRadius: theme.radii.lg, style: .continuous))
            .shadow(
                color: theme.shadows.cardColor,
                radius: theme.shadows.cardRadius,
                y: theme.shadows.cardY
            )
        }
        .buttonStyle(.plain)
        .disabled(isLoading)
        .accessibilityLabel("\(title). \(subtitle)")
    }
}

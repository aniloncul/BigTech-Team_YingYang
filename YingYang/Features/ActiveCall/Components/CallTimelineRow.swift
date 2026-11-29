import SwiftUI

struct CallTimelineRow: View {
    @Environment(\.theme) private var theme
    let step: CallTimelineStep

    var body: some View {
        HStack(alignment: .top, spacing: theme.spacing.sm) {
            Image(systemName: iconName)
                .foregroundStyle(iconColor)
                .padding(.top, theme.spacing.xxs)

            VStack(alignment: .leading, spacing: theme.spacing.xxs) {
                HStack {
                    Text(step.title)
                        .font(theme.typography.cardTitle)
                        .foregroundStyle(step.isCompleted || step.isCurrent
                                         ? theme.colors.textPrimary
                                         : theme.colors.textSecondary)
                    Spacer()
                    if step.isCurrent {
                        StatusPill(text: "Live", icon: .activeCall, tone: .active)
                    } else if step.isCompleted {
                        StatusPill(text: "Done", icon: .check, tone: .success)
                    }
                }
                Text(step.subtitle)
                    .font(theme.typography.caption)
                    .foregroundStyle(theme.colors.textSecondary)
            }
        }
        .padding(.vertical, theme.spacing.xxs)
    }

    private var iconName: String {
        if step.isCompleted {
            return AppIcon.check.systemName
        }
        if step.isCurrent {
            return AppIcon.activeCall.systemName
        }
        return AppIcon.timer.systemName
    }

    private var iconColor: Color {
        if step.isCompleted {
            return theme.colors.statusSuccess
        }
        if step.isCurrent {
            return theme.colors.statusActive
        }
        return theme.colors.textSecondary
    }
}

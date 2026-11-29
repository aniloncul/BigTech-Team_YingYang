import SwiftUI

struct OnboardingStepCard: View {
    @Environment(\.theme) private var theme
    let step: OnboardingStep

    var body: some View {
        DSCard(style: .elevated) {
            HStack {
                StatusPill(text: step.badge, icon: step.icon, tone: .active)
                Spacer()
            }

            Text(step.title)
                .font(theme.typography.heroTitle)
                .foregroundStyle(theme.colors.textPrimary)

            Text(step.subtitle)
                .font(theme.typography.body)
                .foregroundStyle(theme.colors.textSecondary)

            VStack(alignment: .leading, spacing: theme.spacing.sm) {
                ForEach(step.highlights, id: \.self) { item in
                    HStack(alignment: .top, spacing: theme.spacing.xs) {
                        Image(systemName: AppIcon.check.systemName)
                            .foregroundStyle(theme.colors.statusSuccess)
                        Text(item)
                            .font(theme.typography.caption)
                            .foregroundStyle(theme.colors.textPrimary)
                    }
                }
            }
            .padding(.top, theme.spacing.xs)
        }
    }
}

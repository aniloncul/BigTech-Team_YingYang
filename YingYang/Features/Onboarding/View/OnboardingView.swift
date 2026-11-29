import SwiftUI

struct OnboardingView: View {
    @Environment(\.theme) private var theme
    @State var viewModel: OnboardingViewModel
    let onCompleted: () -> Void

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: theme.spacing.lg) {
                HStack(spacing: theme.spacing.xs) {
                    ForEach(viewModel.steps) { step in
                        Capsule()
                            .fill(step.id <= viewModel.currentStepIndex
                                  ? theme.colors.actionPrimary
                                  : theme.colors.borderSubtle)
                            .frame(height: theme.spacing.xxs)
                    }
                }

                OnboardingStepCard(step: viewModel.currentStep)

                if viewModel.isLastStep {
                    DSCard(style: .outlined) {
                        DSSectionHeader(
                            title: "GDPR Transcript Storage (Optional)",
                            subtitle: "Default is OFF. You can change this anytime in Settings."
                        )

                        Toggle(isOn: $viewModel.transcriptConsentGranted) {
                            VStack(alignment: .leading, spacing: theme.spacing.xxs) {
                                Text("Save Call Transcripts")
                                    .font(theme.typography.cardTitle)
                                    .foregroundStyle(theme.colors.textPrimary)
                                Text("Store conversation turns for 30 days in EU ClickHouse storage so you can review your alibis.")
                                    .font(theme.typography.caption)
                                    .foregroundStyle(theme.colors.textSecondary)
                            }
                        }
                        .tint(theme.colors.actionPrimary)
                    }

                    DSBanner(
                        title: "Emergency Disclaimer",
                        message: "Lifeline is a social escape assistant, not an emergency service. In real danger, always dial 112.",
                        icon: .warning,
                        tone: .warning
                    )
                }

                if let errorMessage = viewModel.errorMessage {
                    ErrorBanner(message: errorMessage)
                }

                HStack(spacing: theme.spacing.sm) {
                    if viewModel.currentStepIndex > 0 {
                        DSButton(title: "Back", emphasis: .outline) {
                            viewModel.previousStep()
                        }
                    }

                    if viewModel.isLastStep {
                        DSButton(
                            title: "Get Started",
                            icon: .rescue,
                            emphasis: .primary,
                            size: .hero,
                            isLoading: viewModel.isSubmitting
                        ) {
                            Task {
                                await viewModel.completeOnboarding(onCompleted: onCompleted)
                            }
                        }
                    } else {
                        DSButton(title: "Continue", icon: .chevronRight, emphasis: .primary) {
                            viewModel.nextStep()
                        }
                    }
                }
            }
            .padding(theme.spacing.md)
        }
        .background(theme.colors.bgPrimary.ignoresSafeArea())
        .navigationTitle(AppBrand.current.workingName)
        .navigationBarTitleDisplayMode(.inline)
    }
}

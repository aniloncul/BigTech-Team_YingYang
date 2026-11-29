import SwiftUI

struct HomeView: View {
    @Environment(\.theme) private var theme
    @State var viewModel: HomeViewModel
    let onOpenComposer: () -> Void
    let onCallTriggered: (EscapeCall) -> Void

    var body: some View {
        VStack(spacing: 0) {
            ScrollView {
                VStack(alignment: .leading, spacing: theme.spacing.lg) {
                    DSCard(style: .elevated) {
                        HStack {
                            StatusPill(text: "Verified \(viewModel.snapshot.maskedPhone)", icon: .check, tone: .success)
                            Spacer()
                            StatusPill(text: viewModel.snapshot.voiceLanguage.isoBadge, icon: .language, tone: .active)
                        }

                        DSSectionHeader(
                            title: "Quick Escape Profile",
                            subtitle: "Used for 1-tap instant rescue calls."
                        )

                        DSListRow(
                            icon: .sparkle,
                            title: viewModel.snapshot.scenarioTitle,
                            subtitle: "Default Scenario"
                        ) {
                            StatusPill(text: "0s Delay", icon: .timer, tone: .neutral)
                        }

                        DSListRow(
                            icon: .personas,
                            title: viewModel.snapshot.personaName,
                            subtitle: "\(viewModel.snapshot.voiceLanguage.englishName) · \(viewModel.snapshot.voiceLanguage.gradiumRegionNote)"
                        )
                    }

                    LastCallLatencyBadge(
                        p50Ms: viewModel.snapshot.lastCallP50Ms,
                        p95Ms: viewModel.snapshot.lastCallP95Ms,
                        personaName: viewModel.snapshot.lastCallPersonaName
                    )

                    DSButton(
                        title: "Customize Scenario, Delay & City Context",
                        icon: .settings,
                        emphasis: .outline,
                        action: onOpenComposer
                    )

                    if let errorMessage = viewModel.errorMessage {
                        ErrorBanner(message: errorMessage)
                    }
                }
                .padding(theme.spacing.md)
            }

            VStack(spacing: theme.spacing.xs) {
                RescueTriggerButton(
                    title: "Rescue Me Now",
                    subtitle: "Immediate \(viewModel.snapshot.voiceLanguage.englishName) call from \(viewModel.snapshot.personaName)",
                    isLoading: viewModel.isTriggeringRescue
                ) {
                    Task {
                        await viewModel.triggerImmediateRescue(onCallTriggered: onCallTriggered)
                    }
                }
            }
            .padding(theme.spacing.md)
            .background(theme.colors.bgSecondary)
        }
        .background(theme.colors.bgPrimary.ignoresSafeArea())
        .navigationTitle(AppBrand.current.workingName)
        .task {
            await viewModel.load()
        }
    }
}

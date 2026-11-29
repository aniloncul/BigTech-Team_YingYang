import SwiftUI

struct CallHistoryListView: View {
    @Environment(\.theme) private var theme
    @State var viewModel: CallHistoryViewModel

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: theme.spacing.lg) {
                if let insights = viewModel.insights {
                    DSCard(style: .elevated) {
                        HStack {
                            DSSectionHeader(
                                title: "Latency Diagnostician",
                                subtitle: "Cold-path ClickHouse analysis across \(insights.totalCallsAnalyzed) calls"
                            )
                            StatusPill(text: "\(Int(insights.overallP50Ms)) ms p50", icon: .speed, tone: .success)
                        }

                        HStack(spacing: theme.spacing.md) {
                            VStack(alignment: .leading, spacing: theme.spacing.xxs) {
                                Text("Speculative Hit Rate")
                                    .font(theme.typography.caption)
                                    .foregroundStyle(theme.colors.textSecondary)
                                Text("\(Int(insights.speculativeHitRate * 100))%")
                                    .font(theme.typography.monoMetric)
                                    .foregroundStyle(theme.colors.accentInfo)
                            }
                            VStack(alignment: .leading, spacing: theme.spacing.xxs) {
                                Text("Top Stage")
                                    .font(theme.typography.caption)
                                    .foregroundStyle(theme.colors.textSecondary)
                                Text(insights.topBottleneckStage)
                                    .font(theme.typography.cardTitle)
                                    .foregroundStyle(theme.colors.textPrimary)
                            }
                        }

                        Text(insights.recommendation)
                            .font(theme.typography.caption)
                            .foregroundStyle(theme.colors.textSecondary)
                    }
                }

                if let errorMessage = viewModel.errorMessage {
                    ErrorBanner(message: errorMessage, retryTitle: "Retry") {
                        Task { await viewModel.loadHistory() }
                    }
                }

                if viewModel.calls.isEmpty && !viewModel.isLoading {
                    EmptyStateView(
                        icon: .history,
                        title: "No Escape Calls Yet",
                        message: "Your completed and cancelled +49 escape calls will appear here with ClickHouse latency metrics."
                    )
                } else {
                    DSSectionHeader(title: "Recent Calls")

                    ForEach(viewModel.calls) { call in
                        NavigationLink(value: call.id) {
                            DSCard(style: .outlined) {
                                HStack {
                                    VStack(alignment: .leading, spacing: theme.spacing.xxs) {
                                        Text(call.personaName)
                                            .font(theme.typography.sectionTitle)
                                            .foregroundStyle(theme.colors.textPrimary)
                                        Text("\(call.scenarioTitle) · \(call.language.englishName)")
                                            .font(theme.typography.caption)
                                            .foregroundStyle(theme.colors.textSecondary)
                                    }
                                    Spacer()
                                    StatusPill(
                                        text: call.status.displayTitle,
                                        tone: call.status == .completed ? .success : .neutral
                                    )
                                }

                                HStack {
                                    Text(call.createdAt.formatted(date: .abbreviated, time: .shortened))
                                        .font(theme.typography.caption)
                                        .foregroundStyle(theme.colors.textSecondary)
                                    Spacer()
                                    if let p50 = call.latency?.voiceToVoiceP50Ms {
                                        StatusPill(text: "\(Int(p50)) ms p50", icon: .speed, tone: .active)
                                    }
                                }
                            }
                        }
                        .buttonStyle(.plain)
                    }
                }
            }
            .padding(theme.spacing.md)
        }
        .background(theme.colors.bgPrimary.ignoresSafeArea())
        .navigationTitle("Call History")
        .task {
            await viewModel.loadHistory()
        }
        .refreshable {
            await viewModel.loadHistory()
        }
    }
}

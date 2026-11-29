import SwiftUI

struct CallDetailView: View {
    @Environment(\.theme) private var theme
    let callId: String
    @State var viewModel: CallHistoryViewModel

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: theme.spacing.lg) {
                if let call = viewModel.selectedCallDetail {
                    DSCard(style: .elevated) {
                        HStack {
                            StatusPill(
                                text: call.status.displayTitle,
                                icon: call.status == .completed ? .check : .timer,
                                tone: call.status == .completed ? .success : .neutral
                            )
                            Spacer()
                            StatusPill(text: call.language.isoBadge, icon: .language, tone: .active)
                        }

                        Text(call.personaName)
                            .font(theme.typography.screenTitle)
                            .foregroundStyle(theme.colors.textPrimary)

                        Text("\(call.scenarioTitle) · \(GermanPhoneNumber(validatedE164: call.targetPhoneE164).maskedDisplay)")
                            .font(theme.typography.caption)
                            .foregroundStyle(theme.colors.textSecondary)

                        if let alibi = call.alibi {
                            Text("Alibi: \(alibi.headline)")
                                .font(theme.typography.caption)
                                .foregroundStyle(theme.colors.accentInfo)
                        }
                    }

                    if let latency = call.latency {
                        LatencyBreakdownCard(summary: latency)
                    }

                    TranscriptSectionView(
                        transcriptStored: viewModel.selectedTranscript?.stored ?? call.transcriptStored,
                        turns: viewModel.selectedTranscript?.turns ?? call.transcriptTurns
                    )
                } else if viewModel.isLoadingDetail {
                    DSCard(style: .outlined) {
                        HStack(spacing: theme.spacing.sm) {
                            ProgressView()
                            Text("Loading ClickHouse call telemetry...")
                                .font(theme.typography.body)
                                .foregroundStyle(theme.colors.textSecondary)
                        }
                    }
                }
            }
            .padding(theme.spacing.md)
        }
        .background(theme.colors.bgPrimary.ignoresSafeArea())
        .navigationTitle("Call Telemetry")
        .navigationBarTitleDisplayMode(.inline)
        .task {
            await viewModel.loadDetail(callId: callId)
        }
    }
}

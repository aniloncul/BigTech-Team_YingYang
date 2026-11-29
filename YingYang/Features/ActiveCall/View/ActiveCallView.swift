import SwiftUI

struct ActiveCallView: View {
    @Environment(\.theme) private var theme
    @State var viewModel: ActiveCallViewModel
    let onDismiss: () -> Void

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: theme.spacing.lg) {
                DSCard(style: .elevated) {
                    HStack {
                        StatusPill(
                            text: viewModel.call.status.displayTitle,
                            icon: statusIcon,
                            tone: statusTone
                        )
                        Spacer()
                        StatusPill(text: viewModel.call.language.isoBadge, icon: .language, tone: .neutral)
                    }

                    Text(viewModel.call.personaName)
                        .font(theme.typography.heroTitle)
                        .foregroundStyle(theme.colors.textPrimary)

                    Text("\(viewModel.call.scenarioTitle) · \(GermanPhoneNumber(validatedE164: viewModel.call.targetPhoneE164).maskedDisplay)")
                        .font(theme.typography.caption)
                        .foregroundStyle(theme.colors.textSecondary)

                    Text(viewModel.liveMessage)
                        .font(theme.typography.bodyEmphasis)
                        .foregroundStyle(theme.colors.accentInfo)
                        .padding(theme.spacing.sm)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .background(theme.colors.surfaceSubtle)
                        .clipShape(RoundedRectangle(cornerRadius: theme.radii.sm, style: .continuous))
                }

                if let alibi = viewModel.call.alibi {
                    DSSectionHeader(
                        title: "Tavily Grounded Alibi",
                        subtitle: "Prepared in the ringing window for natural conversation."
                    )
                    TavilyAlibiCard(alibi: alibi)
                }

                DSCard(style: .outlined) {
                    DSSectionHeader(
                        title: "Live SSE Call Timeline",
                        subtitle: "Real-time gateway & PSTN progression"
                    )

                    ForEach(viewModel.timelineSteps) { step in
                        CallTimelineRow(step: step)
                    }
                }

                if let latency = viewModel.call.latency {
                    DSCard(style: .subtle) {
                        DSSectionHeader(title: "Gateway Latency Summary")
                        HStack(spacing: theme.spacing.lg) {
                            VStack(alignment: .leading, spacing: theme.spacing.xxs) {
                                Text("Voice-to-Voice p50")
                                    .font(theme.typography.caption)
                                    .foregroundStyle(theme.colors.textSecondary)
                                Text("\(Int(latency.voiceToVoiceP50Ms)) ms")
                                    .font(theme.typography.monoMetric)
                                    .foregroundStyle(theme.colors.statusSuccess)
                            }
                            VStack(alignment: .leading, spacing: theme.spacing.xxs) {
                                Text("Speculative Saved")
                                    .font(theme.typography.caption)
                                    .foregroundStyle(theme.colors.textSecondary)
                                Text("-\(Int(latency.speculativeSavedMs)) ms")
                                    .font(theme.typography.monoMetric)
                                    .foregroundStyle(theme.colors.accentInfo)
                            }
                            Spacer()
                        }
                    }
                }

                if !viewModel.call.transcriptTurns.isEmpty {
                    DSCard(style: .outlined) {
                        DSSectionHeader(
                            title: "Live Transcript",
                            subtitle: "GDPR opt-in enabled"
                        )
                        ForEach(viewModel.call.transcriptTurns) { turn in
                            VStack(alignment: .leading, spacing: theme.spacing.xxs) {
                                Text(turn.speaker.displayName)
                                    .font(theme.typography.caption)
                                    .foregroundStyle(theme.colors.accentInfo)
                                Text(turn.text)
                                    .font(theme.typography.body)
                                    .foregroundStyle(theme.colors.textPrimary)
                            }
                            .padding(.vertical, theme.spacing.xxs)
                        }
                    }
                }

                if let errorMessage = viewModel.errorMessage {
                    ErrorBanner(message: errorMessage)
                }

                VStack(spacing: theme.spacing.sm) {
                    if viewModel.call.status.isCancellable {
                        DSButton(
                            title: "Cancel Escape Call",
                            icon: .close,
                            emphasis: .danger,
                            size: .hero,
                            isLoading: viewModel.isCancelling
                        ) {
                            Task {
                                await viewModel.cancelCall()
                            }
                        }
                    }

                    if !viewModel.call.status.isActive {
                        DSButton(
                            title: "Done",
                            icon: .check,
                            emphasis: .primary,
                            size: .hero,
                            action: onDismiss
                        )
                    }
                }
            }
            .padding(theme.spacing.md)
        }
        .background(theme.colors.bgPrimary.ignoresSafeArea())
        .navigationTitle("Live Escape Call")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) {
                Button("Close", action: onDismiss)
                    .foregroundStyle(theme.colors.accentInfo)
            }
        }
        .onAppear {
            viewModel.startStreaming()
        }
        .onDisappear {
            viewModel.stopStreaming()
        }
    }

    private var statusIcon: AppIcon {
        switch viewModel.call.status {
        case .completed: .check
        case .cancelled, .failed: .warning
        case .connected, .ringing: .activeCall
        default: .timer
        }
    }

    private var statusTone: DSStatusTone {
        switch viewModel.call.status {
        case .completed: .success
        case .cancelled: .warning
        case .failed: .danger
        case .connected, .ringing, .dialing, .grounding: .active
        case .scheduled: .neutral
        }
    }
}

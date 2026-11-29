import SwiftUI

struct TranscriptSectionView: View {
    @Environment(\.theme) private var theme
    let transcriptStored: Bool
    let turns: [TranscriptTurn]

    var body: some View {
        DSCard(style: .outlined) {
            HStack {
                DSSectionHeader(
                    title: "Call Transcript",
                    subtitle: transcriptStored
                        ? "Stored with explicit GDPR opt-in (30-day TTL)"
                        : "Transcript storage disabled at call time"
                )
                StatusPill(
                    text: transcriptStored ? "Opted In" : "Not Stored",
                    icon: .shield,
                    tone: transcriptStored ? .success : .neutral
                )
            }

            if !transcriptStored {
                DSBanner(
                    title: "Privacy Protected",
                    message: "Only anonymized latency telemetry was recorded for this call. Enable Transcript Storage in Settings for future calls.",
                    icon: .shield,
                    tone: .neutral
                )
            } else if turns.isEmpty {
                Text("No dialogue turns were recorded for this call.")
                    .font(theme.typography.caption)
                    .foregroundStyle(theme.colors.textSecondary)
            } else {
                ForEach(turns) { turn in
                    VStack(alignment: .leading, spacing: theme.spacing.xxs) {
                        HStack {
                            Text(turn.speaker.displayName)
                                .font(theme.typography.caption)
                                .foregroundStyle(theme.colors.accentInfo)
                            Spacer()
                            if turn.interrupted {
                                StatusPill(
                                    text: "Barge-in · \(Int(turn.playedRatio * 100))% played",
                                    tone: .warning
                                )
                            }
                        }
                        Text(turn.text)
                            .font(theme.typography.body)
                            .foregroundStyle(theme.colors.textPrimary)
                    }
                    .padding(theme.spacing.xs)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(theme.colors.surfaceSubtle)
                    .clipShape(RoundedRectangle(cornerRadius: theme.radii.sm, style: .continuous))
                }
            }
        }
    }
}

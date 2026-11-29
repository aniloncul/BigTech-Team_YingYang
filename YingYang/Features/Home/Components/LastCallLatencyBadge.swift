import SwiftUI

struct LastCallLatencyBadge: View {
    @Environment(\.theme) private var theme
    let p50Ms: Double?
    let p95Ms: Double?
    let personaName: String?

    var body: some View {
        DSCard(style: .outlined) {
            HStack {
                DSSectionHeader(
                    title: "Last Call Latency",
                    subtitle: personaName.map { "Caller: \($0) · ClickHouse Telemetry" }
                        ?? "EU-Pinned Voice Gateway · Target p50 ≤ 550 ms"
                )
                StatusPill(
                    text: p50Ms.map { "\(Int($0)) ms p50" } ?? "Ready",
                    icon: .speed,
                    tone: .success
                )
            }

            if let p50Ms, let p95Ms {
                HStack(spacing: theme.spacing.md) {
                    VStack(alignment: .leading, spacing: theme.spacing.xxs) {
                        Text("Gateway p50")
                            .font(theme.typography.caption)
                            .foregroundStyle(theme.colors.textSecondary)
                        Text("\(Int(p50Ms)) ms")
                            .font(theme.typography.monoMetric)
                            .foregroundStyle(theme.colors.statusSuccess)
                    }

                    VStack(alignment: .leading, spacing: theme.spacing.xxs) {
                        Text("Gateway p95")
                            .font(theme.typography.caption)
                            .foregroundStyle(theme.colors.textSecondary)
                        Text("\(Int(p95Ms)) ms")
                            .font(theme.typography.monoMetric)
                            .foregroundStyle(theme.colors.accentInfo)
                    }

                    Spacer()

                    StatusPill(text: "Zero-Resample PCM", tone: .neutral)
                }
            } else {
                Text("Trigger your first escape call to measure Semantic VAD, Speculative LLM, and Gradium TTS latency.")
                    .font(theme.typography.caption)
                    .foregroundStyle(theme.colors.textSecondary)
            }
        }
    }
}

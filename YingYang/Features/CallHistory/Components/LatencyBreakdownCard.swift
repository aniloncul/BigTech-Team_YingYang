import SwiftUI

struct LatencyBreakdownCard: View {
    @Environment(\.theme) private var theme
    let summary: StageLatencySummary

    var body: some View {
        DSCard(style: .elevated) {
            DSSectionHeader(
                title: "ClickHouse Stage Latency Breakdown",
                subtitle: "Microsecond telemetry aggregated per call turn"
            )

            ForEach(LatencyStageRow.rows(from: summary)) { row in
                HStack(alignment: .top, spacing: theme.spacing.sm) {
                    VStack(alignment: .leading, spacing: theme.spacing.xxs) {
                        Text(row.label)
                            .font(theme.typography.cardTitle)
                            .foregroundStyle(theme.colors.textPrimary)
                        Text(row.detail)
                            .font(theme.typography.caption)
                            .foregroundStyle(theme.colors.textSecondary)
                    }
                    Spacer()
                    StatusPill(text: row.valueText, tone: row.tone)
                }
                .padding(.vertical, theme.spacing.xxs)
            }
        }
    }
}

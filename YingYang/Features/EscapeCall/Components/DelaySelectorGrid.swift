import SwiftUI

struct DelaySelectorGrid: View {
    @Environment(\.theme) private var theme
    @Binding var selectedDelaySeconds: Int

    var body: some View {
        DSCard(style: .outlined) {
            DSSectionHeader(
                title: "Call Delay",
                subtitle: "Tavily grounds your alibi during the delay & ringing window."
            )

            LazyVGrid(
                columns: [
                    GridItem(.flexible(), spacing: theme.spacing.xs),
                    GridItem(.flexible(), spacing: theme.spacing.xs)
                ],
                spacing: theme.spacing.xs
            ) {
                ForEach(EscapeDelayOption.options) { option in
                    let isSelected = selectedDelaySeconds == option.seconds
                    DSButton(
                        title: "\(option.label) · \(option.subtitle)",
                        emphasis: isSelected ? .primary : .outline,
                        size: .compact
                    ) {
                        selectedDelaySeconds = option.seconds
                    }
                }
            }
        }
    }
}

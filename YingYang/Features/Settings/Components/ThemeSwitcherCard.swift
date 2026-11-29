import SwiftUI

struct ThemeSwitcherCard: View {
    @Environment(\.theme) private var theme
    let themeProvider: ThemeProvider

    var body: some View {
        DSCard(style: .elevated) {
            DSSectionHeader(
                title: "Live Theme Switcher",
                subtitle: "Active: \(theme.displayName) · Generated from W3C tokens"
            )

            HStack(spacing: theme.spacing.sm) {
                ForEach(ThemeIdentifier.allCases) { identifier in
                    DSButton(
                        title: label(for: identifier),
                        icon: .palette,
                        emphasis: themeProvider.currentThemeID == identifier ? .primary : .outline,
                        size: .compact
                    ) {
                        themeProvider.setTheme(identifier)
                    }
                }
            }
        }
    }

    private func label(for identifier: ThemeIdentifier) -> String {
        switch identifier {
        case .backroomsLiminalDark: "Backrooms Dark"
        case .obsidianStealth: "Obsidian Stealth"
        case .nordicDaylight: "Nordic Daylight"
        }
    }
}

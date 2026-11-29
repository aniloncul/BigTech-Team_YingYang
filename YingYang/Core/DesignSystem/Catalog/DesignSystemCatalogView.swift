import SwiftUI

struct DesignSystemCatalogView: View {
    @Environment(\.theme) private var theme
    let themeProvider: ThemeProvider

    @State private var samplePhone = "17612345678"

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: theme.spacing.lg) {
                DSSectionHeader(
                    title: "Enterprise Design System",
                    subtitle: "Active Theme: \(theme.displayName) · Generated from W3C JSON Tokens"
                )

                DSCard(style: .elevated) {
                    Text("Live Theme Switcher")
                        .font(theme.typography.cardTitle)
                        .foregroundStyle(theme.colors.textPrimary)
                    Text("Swap themes instantaneously with zero feature-code changes.")
                        .font(theme.typography.caption)
                        .foregroundStyle(theme.colors.textSecondary)

                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack(spacing: theme.spacing.sm) {
                            ForEach(ThemeIdentifier.allCases) { id in
                                DSButton(
                                    title: themeLabel(for: id),
                                    emphasis: themeProvider.currentThemeID == id ? .primary : .outline,
                                    size: .compact
                                ) {
                                    themeProvider.setTheme(id)
                                }
                            }
                        }
                    }
                }

                DSSectionHeader(title: "Buttons & Triggers")
                RescueTriggerButton(title: "Rescue Me Now", subtitle: "Immediate +49 escape call") {}
                DSButton(title: "Primary Action", icon: .rescue, emphasis: .primary) {}
                DSButton(title: "Secondary Action", icon: .personas, emphasis: .secondary) {}
                DSButton(title: "Outline Action", icon: .speed, emphasis: .outline) {}
                DSButton(title: "Danger Action", icon: .trash, emphasis: .danger) {}

                DSSectionHeader(title: "Status Pills & Inputs")
                HStack(spacing: theme.spacing.xs) {
                    StatusPill(text: "Connected", icon: .activeCall, tone: .active)
                    StatusPill(text: "Verified", icon: .check, tone: .success)
                    StatusPill(text: "Warning", icon: .warning, tone: .warning)
                    StatusPill(text: "Failed", tone: .danger)
                }

                DSTextField(
                    label: "German Mobile Number",
                    placeholder: "176 12345678",
                    text: $samplePhone,
                    prefix: "+49",
                    keyboardType: .phonePad,
                    helperText: "Verified via Vonage Verify v2"
                )

                DSSectionHeader(title: "Persona Card")
                PersonaCard(
                    name: "Marcus Weber",
                    roleSubtitle: "VP Engineering · Urgent Boss",
                    traits: ["Authoritative", "Concise", "Closed Qs"],
                    sampleLine: "Hey, production deploy is red — can you step out and join the bridge right now?",
                    isSelected: true
                )

                DSBanner(
                    title: "Zero-Hardcoded UI Guarantee",
                    message: "Features/ cannot access raw Color, Font, or Spacing literals.",
                    icon: .shield,
                    tone: .success
                )
            }
            .padding(theme.spacing.md)
        }
        .background(theme.colors.bgPrimary.ignoresSafeArea())
        .navigationTitle("Design System Catalog")
    }

    private func themeLabel(for id: ThemeIdentifier) -> String {
        switch id {
        case .backroomsLiminalDark: "Backrooms Dark"
        case .obsidianStealth: "Obsidian Stealth"
        case .nordicDaylight: "Nordic Daylight"
        }
    }
}

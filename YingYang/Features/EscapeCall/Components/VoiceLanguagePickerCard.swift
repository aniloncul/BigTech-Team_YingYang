import SwiftUI

struct VoiceLanguagePickerCard: View {
    @Environment(\.theme) private var theme
    let selectedLanguage: VoiceLanguage
    let onSelect: (VoiceLanguage) -> Void

    var body: some View {
        DSCard(style: .outlined) {
            DSSectionHeader(
                title: "Gradium Voice Language",
                subtitle: "5 EU-pinned languages · Zero-Resample 16 kHz PCM"
            )

            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: theme.spacing.xs) {
                    ForEach(VoiceLanguage.allCases) { language in
                        DSButton(
                            title: "\(language.isoBadge) · \(language.englishName)",
                            emphasis: selectedLanguage == language ? .primary : .outline,
                            size: .compact
                        ) {
                            onSelect(language)
                        }
                    }
                }
            }

            Text("Opening preview: “\(selectedLanguage.nativeGreeting)”")
                .font(theme.typography.caption)
                .foregroundStyle(theme.colors.textSecondary)
                .padding(theme.spacing.xs)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(theme.colors.surfaceSubtle)
                .clipShape(RoundedRectangle(cornerRadius: theme.radii.sm, style: .continuous))
        }
    }
}

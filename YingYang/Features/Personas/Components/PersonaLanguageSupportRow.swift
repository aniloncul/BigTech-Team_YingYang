import SwiftUI

struct PersonaLanguageSupportRow: View {
    @Environment(\.theme) private var theme
    let supportedLanguages: [VoiceLanguage]
    let activeLanguage: VoiceLanguage

    var body: some View {
        HStack(spacing: theme.spacing.xs) {
            ForEach(supportedLanguages) { lang in
                StatusPill(
                    text: lang.isoBadge,
                    icon: lang == activeLanguage ? .language : nil,
                    tone: lang == activeLanguage ? .active : .neutral
                )
            }
        }
    }
}

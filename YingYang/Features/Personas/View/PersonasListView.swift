import SwiftUI

struct PersonasListView: View {
    @Environment(\.theme) private var theme
    @State var viewModel: PersonasViewModel

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: theme.spacing.lg) {
                DSCard(style: .outlined) {
                    DSSectionHeader(
                        title: "Preview Voice Language",
                        subtitle: "Tap a language to preview each persona's Gradium EU script."
                    )

                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack(spacing: theme.spacing.xs) {
                            ForEach(VoiceLanguage.allCases) { lang in
                                DSButton(
                                    title: "\(lang.isoBadge) · \(lang.englishName)",
                                    emphasis: viewModel.previewLanguage == lang ? .primary : .outline,
                                    size: .compact
                                ) {
                                    viewModel.selectPreviewLanguage(lang)
                                }
                            }
                        }
                    }
                }

                if let errorMessage = viewModel.errorMessage {
                    ErrorBanner(message: errorMessage, retryTitle: "Retry") {
                        Task { await viewModel.load() }
                    }
                }

                ForEach(viewModel.personas) { persona in
                    VStack(alignment: .leading, spacing: theme.spacing.xs) {
                        PersonaCard(
                            name: persona.name,
                            roleSubtitle: persona.roleTitle,
                            traits: persona.traits,
                            sampleLine: persona.sampleLine(for: viewModel.previewLanguage),
                            isSelected: viewModel.defaultPersonaId == persona.id
                        ) {
                            viewModel.setDefaultPersona(persona)
                        }

                        PersonaLanguageSupportRow(
                            supportedLanguages: persona.supportedLanguages,
                            activeLanguage: viewModel.previewLanguage
                        )
                    }
                }
            }
            .padding(theme.spacing.md)
        }
        .background(theme.colors.bgPrimary.ignoresSafeArea())
        .navigationTitle("Caller Personas")
        .task {
            await viewModel.load()
        }
    }
}

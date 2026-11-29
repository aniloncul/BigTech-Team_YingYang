import SwiftUI

struct EscapeCallComposerView: View {
    @Environment(\.theme) private var theme
    @State var viewModel: EscapeCallViewModel
    let onCallTriggered: (EscapeCall) -> Void

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: theme.spacing.lg) {
                DSSectionHeader(
                    title: "1. Escape Scenario",
                    subtitle: "Choose the situation you need to step away from."
                )

                ForEach(viewModel.scenarios) { scenario in
                    let isSelected = viewModel.selectedScenarioId == scenario.id
                    Button {
                        viewModel.selectScenario(scenario)
                    } label: {
                        DSCard(style: isSelected ? .elevated : .outlined) {
                            HStack {
                                Text(scenario.title)
                                    .font(theme.typography.sectionTitle)
                                    .foregroundStyle(theme.colors.textPrimary)
                                Spacer()
                                StatusPill(
                                    text: isSelected ? "Selected" : scenario.urgencyBadge,
                                    icon: isSelected ? .check : .sparkle,
                                    tone: isSelected ? .active : .neutral
                                )
                            }
                            Text(scenario.subtitle)
                                .font(theme.typography.caption)
                                .foregroundStyle(theme.colors.textSecondary)
                        }
                        .overlay(
                            RoundedRectangle(cornerRadius: theme.radii.md, style: .continuous)
                                .stroke(
                                    isSelected ? theme.colors.actionPrimary : theme.colors.borderSubtle.opacity(0),
                                    lineWidth: 2
                                )
                        )
                    }
                    .buttonStyle(.plain)
                }

                DSSectionHeader(
                    title: "2. Caller Persona",
                    subtitle: "Who is calling your +49 mobile?"
                )

                ForEach(viewModel.personas) { persona in
                    PersonaCard(
                        name: persona.name,
                        roleSubtitle: persona.roleTitle,
                        traits: persona.traits,
                        sampleLine: persona.sampleLine(for: viewModel.selectedLanguage),
                        isSelected: viewModel.selectedPersonaId == persona.id
                    ) {
                        viewModel.selectPersona(persona)
                    }
                }

                VoiceLanguagePickerCard(selectedLanguage: viewModel.selectedLanguage) { lang in
                    viewModel.selectLanguage(lang)
                }

                DelaySelectorGrid(selectedDelaySeconds: $viewModel.selectedDelaySeconds)

                DSCard(style: .outlined) {
                    DSSectionHeader(
                        title: "Tavily Ringing-Window Grounding (Optional)",
                        subtitle: "Add a German city and context note for live transit/weather alibi enrichment."
                    )

                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack(spacing: theme.spacing.xs) {
                            ForEach(EscapeDelayOption.suggestedGermanCities, id: \.self) { city in
                                DSButton(
                                    title: city,
                                    emphasis: viewModel.cityInput == city ? .secondary : .outline,
                                    size: .compact
                                ) {
                                    viewModel.cityInput = city
                                }
                            }
                        }
                    }

                    DSTextField(
                        label: "German City",
                        placeholder: "Berlin",
                        text: $viewModel.cityInput,
                        helperText: "Used during ringing window for real local context."
                    )

                    DSTextField(
                        label: "Context Note",
                        placeholder: "e.g. Stuck in long sprint review",
                        text: $viewModel.contextNoteInput,
                        helperText: "Kept concise for opening alibi."
                    )
                }

                if let errorMessage = viewModel.errorMessage {
                    ErrorBanner(message: errorMessage)
                }

                RescueTriggerButton(
                    title: viewModel.selectedDelaySeconds == 0
                        ? "Trigger Escape Call Now"
                        : "Schedule Escape Call (\(viewModel.selectedDelaySeconds)s)",
                    subtitle: "Calls your verified +49 number in \(viewModel.selectedLanguage.englishName)",
                    isLoading: viewModel.isSubmitting
                ) {
                    Task {
                        await viewModel.triggerCall(onCallTriggered: onCallTriggered)
                    }
                }
            }
            .padding(theme.spacing.md)
        }
        .background(theme.colors.bgPrimary.ignoresSafeArea())
        .navigationTitle("Escape Call Setup")
        .navigationBarTitleDisplayMode(.inline)
        .task {
            await viewModel.loadCatalog()
        }
    }
}

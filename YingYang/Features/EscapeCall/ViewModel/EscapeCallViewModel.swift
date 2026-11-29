import Foundation
import Observation

@Observable
final class EscapeCallViewModel {
    var scenarios: [EscapeScenario] = []
    var personas: [Persona] = []

    var selectedScenarioId: String
    var selectedPersonaId: String
    var selectedLanguage: VoiceLanguage
    var selectedDelaySeconds: Int = 0
    var cityInput: String = "Berlin"
    var contextNoteInput: String = ""

    var isLoadingCatalog: Bool = false
    var isSubmitting: Bool = false
    var errorMessage: String?

    private let catalogRepository: any CatalogRepository
    private let triggerEscapeCallUseCase: TriggerEscapeCallUseCase
    private let notificationService: any NotificationServiceProtocol
    private var preferences: any UserPreferencesStoreProtocol
    private let haptics: any HapticsServiceProtocol

    init(
        catalogRepository: any CatalogRepository,
        triggerEscapeCallUseCase: TriggerEscapeCallUseCase,
        notificationService: any NotificationServiceProtocol,
        preferences: any UserPreferencesStoreProtocol,
        haptics: any HapticsServiceProtocol
    ) {
        self.catalogRepository = catalogRepository
        self.triggerEscapeCallUseCase = triggerEscapeCallUseCase
        self.notificationService = notificationService
        self.preferences = preferences
        self.haptics = haptics

        self.selectedScenarioId = preferences.defaultScenarioId
        self.selectedPersonaId = preferences.defaultPersonaId
        self.selectedLanguage = preferences.defaultLanguage
    }

    func loadCatalog() async {
        isLoadingCatalog = true
        defer { isLoadingCatalog = false }

        do {
            async let loadedScenarios = catalogRepository.fetchScenarios()
            async let loadedPersonas = catalogRepository.fetchPersonas()
            scenarios = try await loadedScenarios
            personas = try await loadedPersonas

            if !scenarios.contains(where: { $0.id == selectedScenarioId }), let first = scenarios.first {
                selectedScenarioId = first.id
            }
            if !personas.contains(where: { $0.id == selectedPersonaId }), let first = personas.first {
                selectedPersonaId = first.id
            }
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    func selectScenario(_ scenario: EscapeScenario) {
        haptics.impactLight()
        selectedScenarioId = scenario.id
        selectedPersonaId = scenario.recommendedPersonaId
    }

    func selectPersona(_ persona: Persona) {
        haptics.impactLight()
        selectedPersonaId = persona.id
    }

    func selectLanguage(_ language: VoiceLanguage) {
        haptics.impactLight()
        selectedLanguage = language
    }

    func triggerCall(onCallTriggered: (EscapeCall) -> Void) async {
        isSubmitting = true
        errorMessage = nil
        haptics.impactMedium()
        defer { isSubmitting = false }

        preferences.defaultScenarioId = selectedScenarioId
        preferences.defaultPersonaId = selectedPersonaId
        preferences.defaultLanguage = selectedLanguage

        let config = EscapeCallConfiguration(
            scenarioId: selectedScenarioId,
            personaId: selectedPersonaId,
            language: selectedLanguage,
            delaySeconds: selectedDelaySeconds,
            city: cityInput.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty ? nil : cityInput,
            contextNote: contextNoteInput.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty ? nil : contextNoteInput
        )

        do {
            let call = try await triggerEscapeCallUseCase.execute(configuration: config)
            if selectedDelaySeconds > 0 {
                await notificationService.scheduleCountdownReminder(
                    callId: call.id,
                    delaySeconds: selectedDelaySeconds,
                    personaName: call.personaName
                )
            }
            haptics.notifySuccess()
            onCallTriggered(call)
        } catch {
            haptics.notifyError()
            errorMessage = error.localizedDescription
        }
    }
}

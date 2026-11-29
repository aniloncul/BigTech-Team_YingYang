import Foundation
import Observation

@Observable
final class HomeViewModel {
    var snapshot = HomeDashboardSnapshot(
        scenarioTitle: "Boring Meeting",
        personaName: "Marcus Weber",
        voiceLanguage: .en,
        maskedPhone: "+49 176 •••• 78",
        lastCallP50Ms: nil,
        lastCallP95Ms: nil,
        lastCallPersonaName: nil
    )
    var isTriggeringRescue: Bool = false
    var errorMessage: String?

    private let catalogRepository: any CatalogRepository
    private let callRepository: any CallRepository
    private let triggerEscapeCallUseCase: TriggerEscapeCallUseCase
    private let preferences: any UserPreferencesStoreProtocol
    private let haptics: any HapticsServiceProtocol

    init(
        catalogRepository: any CatalogRepository,
        callRepository: any CallRepository,
        triggerEscapeCallUseCase: TriggerEscapeCallUseCase,
        preferences: any UserPreferencesStoreProtocol,
        haptics: any HapticsServiceProtocol
    ) {
        self.catalogRepository = catalogRepository
        self.callRepository = callRepository
        self.triggerEscapeCallUseCase = triggerEscapeCallUseCase
        self.preferences = preferences
        self.haptics = haptics
    }

    func load() async {
        let language = preferences.defaultLanguage
        let personaId = preferences.defaultPersonaId
        let scenarioId = preferences.defaultScenarioId
        let cachedUser = preferences.loadCachedUser()
        let maskedPhone = cachedUser?.verifiedPhone?.maskedDisplay ?? "+49 176 •••• 78"

        let personas = (try? await catalogRepository.fetchPersonas()) ?? []
        let scenarios = (try? await catalogRepository.fetchScenarios()) ?? []
        let calls = (try? await callRepository.fetchCalls()) ?? []

        let activePersona = personas.first(where: { $0.id == personaId }) ?? personas.first
        let activeScenario = scenarios.first(where: { $0.id == scenarioId }) ?? scenarios.first
        let latestWithLatency = calls.first(where: { $0.latency != nil })

        snapshot = HomeDashboardSnapshot(
            scenarioTitle: activeScenario?.title ?? "Boring Meeting",
            personaName: activePersona?.name ?? "Marcus Weber",
            voiceLanguage: language,
            maskedPhone: maskedPhone,
            lastCallP50Ms: latestWithLatency?.latency?.voiceToVoiceP50Ms,
            lastCallP95Ms: latestWithLatency?.latency?.voiceToVoiceP95Ms,
            lastCallPersonaName: latestWithLatency?.personaName
        )
    }

    func triggerImmediateRescue(onCallTriggered: (EscapeCall) -> Void) async {
        isTriggeringRescue = true
        errorMessage = nil
        haptics.impactMedium()
        defer { isTriggeringRescue = false }

        do {
            let config = EscapeCallConfiguration(
                scenarioId: preferences.defaultScenarioId,
                personaId: preferences.defaultPersonaId,
                language: preferences.defaultLanguage,
                delaySeconds: 0,
                city: "Berlin",
                contextNote: nil
            )
            let call = try await triggerEscapeCallUseCase.execute(configuration: config)
            haptics.notifySuccess()
            onCallTriggered(call)
        } catch {
            haptics.notifyError()
            errorMessage = error.localizedDescription
        }
    }
}

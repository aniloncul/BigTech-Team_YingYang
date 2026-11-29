import Foundation
import Observation

@Observable
final class PersonasViewModel {
    var personas: [Persona] = []
    var previewLanguage: VoiceLanguage
    var defaultPersonaId: String
    var isLoading: Bool = false
    var errorMessage: String?

    private let catalogRepository: any CatalogRepository
    private var preferences: any UserPreferencesStoreProtocol
    private let haptics: any HapticsServiceProtocol

    init(
        catalogRepository: any CatalogRepository,
        preferences: any UserPreferencesStoreProtocol,
        haptics: any HapticsServiceProtocol
    ) {
        self.catalogRepository = catalogRepository
        self.preferences = preferences
        self.haptics = haptics
        self.previewLanguage = preferences.defaultLanguage
        self.defaultPersonaId = preferences.defaultPersonaId
    }

    func load() async {
        isLoading = true
        errorMessage = nil
        defer { isLoading = false }

        do {
            personas = try await catalogRepository.fetchPersonas()
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    func selectPreviewLanguage(_ language: VoiceLanguage) {
        haptics.impactLight()
        previewLanguage = language
    }

    func setDefaultPersona(_ persona: Persona) {
        haptics.notifySuccess()
        defaultPersonaId = persona.id
        preferences.defaultPersonaId = persona.id
        preferences.defaultLanguage = previewLanguage
    }
}

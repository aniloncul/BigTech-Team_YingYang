import Foundation

struct HomeDashboardSnapshot: Equatable {
    let scenarioTitle: String
    let personaName: String
    let voiceLanguage: VoiceLanguage
    let maskedPhone: String
    let lastCallP50Ms: Double?
    let lastCallP95Ms: Double?
    let lastCallPersonaName: String?
}

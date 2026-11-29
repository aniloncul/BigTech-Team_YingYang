import Foundation

nonisolated struct Persona: Identifiable, Equatable, Hashable, Codable, Sendable {
    let id: String
    let name: String
    let roleTitle: String
    let description: String
    let traits: [String]
    let supportedLanguages: [VoiceLanguage]
    let sampleScripts: [VoiceLanguage: String]
    let voiceProfileId: String

    func sampleLine(for language: VoiceLanguage) -> String {
        sampleScripts[language] ?? sampleScripts[.en] ?? language.nativeGreeting
    }
}

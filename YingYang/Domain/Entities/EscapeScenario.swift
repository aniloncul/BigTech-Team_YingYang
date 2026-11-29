import Foundation

nonisolated struct EscapeScenario: Identifiable, Equatable, Hashable, Codable, Sendable {
    let id: String
    let title: String
    let subtitle: String
    let defaultContextHint: String
    let urgencyBadge: String
    let recommendedPersonaId: String
}

import Foundation

nonisolated protocol CatalogRepository: Sendable {
    func fetchPersonas() async throws -> [Persona]
    func fetchScenarios() async throws -> [EscapeScenario]
}

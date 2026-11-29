import Foundation

nonisolated protocol ConsentRepository: Sendable {
    func updateConsent(type: ConsentType, granted: Bool) async throws -> PrivacyConsent
}

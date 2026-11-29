import Foundation

nonisolated struct UpdatePrivacyConsentUseCase: Sendable {
    private let repository: any ConsentRepository

    init(repository: any ConsentRepository) {
        self.repository = repository
    }

    func execute(type: ConsentType = .transcriptStorage, granted: Bool) async throws -> PrivacyConsent {
        try await repository.updateConsent(type: type, granted: granted)
    }
}

import Foundation

nonisolated struct VerifyGermanPhoneUseCase: Sendable {
    private let repository: any PhoneRepository

    init(repository: any PhoneRepository) {
        self.repository = repository
    }

    func start(rawInput: String) async throws -> PhoneVerificationChallenge {
        let phone = try GermanPhoneNumber.validate(rawInput).get()
        return try await repository.startVerification(phone: phone)
    }

    func verify(requestId: String, code: String) async throws -> User {
        let trimmed = code.trimmingCharacters(in: .whitespacesAndNewlines)
        guard trimmed.count == 6, trimmed.allSatisfy(\.isNumber) else {
            throw AppError.validation("Enter the 6-digit verification code sent via SMS.")
        }
        return try await repository.checkVerification(requestId: requestId, code: trimmed)
    }
}

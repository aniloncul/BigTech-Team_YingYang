import Foundation

nonisolated struct PhoneVerificationChallenge: Equatable, Sendable {
    let requestId: String
    let e164: String
    let expiresInSeconds: Int
}

nonisolated protocol PhoneRepository: Sendable {
    func startVerification(phone: GermanPhoneNumber) async throws -> PhoneVerificationChallenge
    func checkVerification(requestId: String, code: String) async throws -> User
}

import Foundation

nonisolated struct User: Identifiable, Equatable, Codable, Sendable {
    let id: String
    let email: String
    let displayName: String
    let verifiedPhone: GermanPhoneNumber?
    let defaultLanguage: VoiceLanguage
    let transcriptStorageConsent: Bool
    let createdAt: Date?

    var isPhoneVerified: Bool {
        verifiedPhone != nil
    }
}

nonisolated struct AuthSession: Equatable, Codable, Sendable {
    let accessToken: String
    let refreshToken: String
    let user: User
}

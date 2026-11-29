import Foundation

nonisolated enum ConsentType: String, Codable, Sendable {
    case transcriptStorage = "transcript_storage"
}

nonisolated struct PrivacyConsent: Equatable, Codable, Sendable {
    let type: ConsentType
    let granted: Bool
    let updatedAt: Date
}

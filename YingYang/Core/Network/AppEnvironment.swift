import Foundation

nonisolated enum BackendMode: String, CaseIterable, Codable, Identifiable, Sendable {
    case simulated
    case live

    var id: String { rawValue }

    var displayName: String {
        switch self {
        case .simulated: "Simulated (Offline Demo)"
        case .live: "Live Backend (FastAPI)"
        }
    }
}

nonisolated struct AppEnvironment: Equatable, Codable, Sendable {
    var mode: BackendMode
    var liveBaseURLString: String
    let googleClientID: String
    let googleRedirectURI: String

    var liveBaseURL: URL {
        URL(string: liveBaseURLString.trimmingCharacters(in: .whitespacesAndNewlines))
            ?? URL(string: "http://127.0.0.1:8000")!
    }

    static let defaultSimulated = AppEnvironment(
        mode: .simulated,
        liveBaseURLString: "http://127.0.0.1:8000",
        googleClientID: "lifeline-ios-client.apps.googleusercontent.com",
        googleRedirectURI: "com.lifeline.yingyang:/oauth2redirect"
    )
}

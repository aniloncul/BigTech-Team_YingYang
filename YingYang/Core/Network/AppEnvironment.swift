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
    static let defaultSimulatorBaseURLString = "http://127.0.0.1:8000"
    static let defaultDeviceBaseURLString = "https://captain-images-strength-kingston.trycloudflare.com"

    static var isPhysicalDevice: Bool {
        #if targetEnvironment(simulator)
        return false
        #else
        return true
        #endif
    }

    static var defaultLiveBaseURLString: String {
        isPhysicalDevice ? defaultDeviceBaseURLString : defaultSimulatorBaseURLString
    }

    static func normalizeBaseURLString(_ raw: String) -> String {
        var trimmed = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        while trimmed.hasSuffix("/") {
            trimmed.removeLast()
        }
        guard !trimmed.isEmpty else {
            return defaultLiveBaseURLString
        }
        let lower = trimmed.lowercased()
        if !lower.hasPrefix("http://") && !lower.hasPrefix("https://") {
            let isLikelyLocalHost = lower.hasPrefix("127.")
                || lower.hasPrefix("localhost")
                || lower.hasPrefix("10.")
                || lower.hasPrefix("192.168.")
                || lower.hasPrefix("172.")
                || lower.contains(".local")
            trimmed = (isLikelyLocalHost ? "http://" : "https://") + trimmed
        }
        return trimmed
    }

    static func isLoopbackURL(_ raw: String) -> Bool {
        let normalized = normalizeBaseURLString(raw)
        guard let host = URL(string: normalized)?.host?.lowercased() else {
            return false
        }
        return host == "127.0.0.1" || host == "localhost" || host == "::1"
    }

    var mode: BackendMode
    var liveBaseURLString: String
    let googleClientID: String
    let googleRedirectURI: String

    var liveBaseURL: URL {
        URL(string: Self.normalizeBaseURLString(liveBaseURLString))
            ?? URL(string: Self.defaultLiveBaseURLString)!
    }

    static let defaultSimulated = AppEnvironment(
        mode: .simulated,
        liveBaseURLString: defaultLiveBaseURLString,
        googleClientID: "lifeline-ios-client.apps.googleusercontent.com",
        googleRedirectURI: "com.lifeline.yingyang:/oauth2redirect"
    )
}

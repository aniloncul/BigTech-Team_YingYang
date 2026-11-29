import Foundation

nonisolated enum AppError: Error, LocalizedError, Equatable, Sendable {
    case network(String)
    case unauthorized
    case validation(String)
    case phoneNotVerified
    case server(code: Int, message: String)
    case cancelled
    case unknown(String)

    var errorDescription: String? {
        switch self {
        case .network(let message):
            return message
        case .unauthorized:
            return "Your session expired. Please sign in again."
        case .validation(let message):
            return message
        case .phoneNotVerified:
            return "Please verify your German (+49) mobile number before triggering an escape call."
        case .server(let code, let message):
            return "Server error (\(code)): \(message)"
        case .cancelled:
            return "The operation was cancelled."
        case .unknown(let message):
            return message
        }
    }
}

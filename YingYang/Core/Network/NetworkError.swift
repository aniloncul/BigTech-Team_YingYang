import Foundation

nonisolated enum NetworkError: Error, LocalizedError, Equatable, Sendable {
    case invalidURL
    case transport(String)
    case unauthorized
    case httpStatus(Int, String?)
    case decodingFailed(String)
    case sseStreamClosed
    case cancelled

    var errorDescription: String? {
        switch self {
        case .invalidURL:
            return "Invalid backend URL configuration."
        case .transport(let message):
            return "Network connection failed: \(message)"
        case .unauthorized:
            return "Authentication expired or invalid."
        case .httpStatus(let code, let message):
            return message ?? "Request failed with HTTP \(code)."
        case .decodingFailed(let detail):
            return "Failed to parse server response: \(detail)"
        case .sseStreamClosed:
            return "Live call stream closed."
        case .cancelled:
            return "Request cancelled."
        }
    }

    func toAppError() -> AppError {
        switch self {
        case .invalidURL:
            return .validation("Invalid backend URL.")
        case .transport(let message):
            return .network(message)
        case .unauthorized:
            return .unauthorized
        case .httpStatus(let code, let message):
            if code == 401 { return .unauthorized }
            return .server(code: code, message: message ?? "Unexpected server error")
        case .decodingFailed(let detail):
            return .server(code: 500, message: detail)
        case .sseStreamClosed:
            return .network("Call event stream ended unexpectedly.")
        case .cancelled:
            return .cancelled
        }
    }
}

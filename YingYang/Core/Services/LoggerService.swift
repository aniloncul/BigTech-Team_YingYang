import Foundation
import os

nonisolated final class LoggerService: Sendable {
    private let logger = Logger(subsystem: "com.lifeline.yingyang", category: "Lifeline")

    func info(_ message: String) {
        logger.info("\(message, privacy: .public)")
    }

    func warning(_ message: String) {
        logger.warning("\(message, privacy: .public)")
    }

    func error(_ message: String) {
        logger.error("\(message, privacy: .public)")
    }

    static func maskPhone(_ e164: String) -> String {
        guard e164.count > 6 else { return "***" }
        return "\(e164.prefix(5))****\(e164.suffix(2))"
    }
}

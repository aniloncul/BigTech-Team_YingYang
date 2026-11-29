import Foundation

nonisolated struct TriggerEscapeCallUseCase: Sendable {
    private let repository: any CallRepository

    init(repository: any CallRepository) {
        self.repository = repository
    }

    func execute(configuration: EscapeCallConfiguration) async throws -> EscapeCall {
        let allowedDelays = [0, 30, 60, 120]
        guard allowedDelays.contains(configuration.delaySeconds) else {
            throw AppError.validation("Delay must be 0, 30, 60, or 120 seconds.")
        }
        return try await repository.triggerEscapeCall(configuration: configuration)
    }

    func cancel(callId: String) async throws -> EscapeCall {
        try await repository.cancelCall(callId: callId)
    }
}

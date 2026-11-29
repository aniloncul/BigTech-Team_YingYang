import Foundation

nonisolated struct StreamActiveCallUseCase: Sendable {
    private let repository: any CallRepository

    init(repository: any CallRepository) {
        self.repository = repository
    }

    func stream(callId: String) -> AsyncThrowingStream<CallStreamEvent, Error> {
        repository.streamCallEvents(callId: callId)
    }

    func refreshDetail(callId: String) async throws -> EscapeCall {
        try await repository.fetchCallDetail(callId: callId)
    }
}

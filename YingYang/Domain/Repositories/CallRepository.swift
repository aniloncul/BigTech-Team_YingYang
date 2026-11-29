import Foundation

nonisolated struct TranscriptResult: Equatable, Sendable {
    let callId: String
    let stored: Bool
    let turns: [TranscriptTurn]
}

nonisolated protocol CallRepository: Sendable {
    func triggerEscapeCall(configuration: EscapeCallConfiguration) async throws -> EscapeCall
    func cancelCall(callId: String) async throws -> EscapeCall
    func fetchCalls() async throws -> [EscapeCall]
    func fetchCallDetail(callId: String) async throws -> EscapeCall
    func fetchTranscript(callId: String) async throws -> TranscriptResult
    func fetchLatencyInsights() async throws -> LatencyInsights
    func streamCallEvents(callId: String) -> AsyncThrowingStream<CallStreamEvent, Error>
}

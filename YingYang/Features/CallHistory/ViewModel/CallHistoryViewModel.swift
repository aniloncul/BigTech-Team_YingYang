import Foundation
import Observation

@Observable
final class CallHistoryViewModel {
    var calls: [EscapeCall] = []
    var insights: LatencyInsights?
    var selectedCallDetail: EscapeCall?
    var selectedTranscript: TranscriptResult?
    var isLoading: Bool = false
    var isLoadingDetail: Bool = false
    var errorMessage: String?

    private let callRepository: any CallRepository

    init(callRepository: any CallRepository) {
        self.callRepository = callRepository
    }

    func loadHistory() async {
        isLoading = true
        errorMessage = nil
        defer { isLoading = false }

        do {
            async let loadedCalls = callRepository.fetchCalls()
            async let loadedInsights = callRepository.fetchLatencyInsights()
            calls = try await loadedCalls
            insights = try? await loadedInsights
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    func loadDetail(callId: String) async {
        isLoadingDetail = true
        defer { isLoadingDetail = false }

        do {
            async let detail = callRepository.fetchCallDetail(callId: callId)
            async let transcript = callRepository.fetchTranscript(callId: callId)
            selectedCallDetail = try await detail
            selectedTranscript = try? await transcript
        } catch {
            errorMessage = error.localizedDescription
        }
    }
}

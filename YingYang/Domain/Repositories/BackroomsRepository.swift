import Foundation

nonisolated struct MotivationSuggestionResult: Equatable, Sendable {
    let motivation: String
    let usedLocalNews: Bool
    let newsHeadline: String?
    let newsURL: String?
    let city: String?

    init(
        motivation: String,
        usedLocalNews: Bool = false,
        newsHeadline: String? = nil,
        newsURL: String? = nil,
        city: String? = nil
    ) {
        self.motivation = motivation
        self.usedLocalNews = usedLocalNews
        self.newsHeadline = newsHeadline
        self.newsURL = newsURL
        self.city = city
    }
}

nonisolated protocol BackroomsRepository: Sendable {
    func saveTargetPhone(countryCode: String, nationalNumber: String) async throws -> String
    func fetchCallers() async throws -> [BackroomsCaller]
    func saveCaller(_ caller: BackroomsCaller, isNew: Bool) async throws -> BackroomsCaller
    func deleteCaller(id: String) async throws
    func fetchVoicePreviewAudio(
        voice: VoiceUrgency,
        gender: CallerGender,
        age: CallerAge,
        callerName: String?,
        motivation: String?
    ) async throws -> Data?
    func suggestMotivation(
        gender: CallerGender,
        age: CallerAge,
        voice: VoiceUrgency,
        callerName: String?,
        previousMotivations: [String],
        city: String?,
        includeLocalNews: Bool
    ) async throws -> MotivationSuggestionResult
    func fetchCallerLineNumber() async -> String?
    func scheduleExitCall(
        caller: BackroomsCaller,
        delaySeconds: Int,
        targetPhone: String
    ) async throws -> ExitCallScheduleResult
    func cancelExitCall(callId: String) async throws
}

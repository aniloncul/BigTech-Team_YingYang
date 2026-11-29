import Foundation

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
        previousMotivations: [String]
    ) async throws -> String
    func fetchCallerLineNumber() async -> String?
    func scheduleExitCall(
        caller: BackroomsCaller,
        delaySeconds: Int,
        targetPhone: String
    ) async throws -> ExitCallScheduleResult
    func cancelExitCall(callId: String) async throws
}

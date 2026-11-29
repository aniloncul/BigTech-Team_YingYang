import Foundation
import Observation

@Observable
final class PhoneVerificationViewModel {
    var nationalNumberInput: String = ""
    var otpCodeInput: String = ""
    var step: PhoneVerificationStep = .enterNumber
    var backendMode: BackendMode
    var liveBaseURLString: String
    var isLoading: Bool = false
    var errorMessage: String?
    var resendRemainingSeconds: Int = 0

    private let verifyUseCase: VerifyGermanPhoneUseCase
    private let onUpdateBackendEnvironment: (BackendMode, String) async -> Void
    private let hasLiveSession: () -> Bool
    private let haptics: any HapticsServiceProtocol
    private var countdownTask: Task<Void, Never>?

    init(
        verifyUseCase: VerifyGermanPhoneUseCase,
        initialEnvironment: AppEnvironment,
        onUpdateBackendEnvironment: @escaping (BackendMode, String) async -> Void,
        hasLiveSession: @escaping () -> Bool,
        haptics: any HapticsServiceProtocol
    ) {
        self.verifyUseCase = verifyUseCase
        self.backendMode = initialEnvironment.mode
        self.liveBaseURLString = initialEnvironment.liveBaseURLString
        self.onUpdateBackendEnvironment = onUpdateBackendEnvironment
        self.hasLiveSession = hasLiveSession
        self.haptics = haptics
    }

    var canResend: Bool {
        resendRemainingSeconds == 0 && !isLoading
    }

    var isLiveMode: Bool {
        backendMode == .live
    }

    func setBackendMode(_ mode: BackendMode, onRequireReauth: () -> Void) async {
        backendMode = mode
        errorMessage = nil
        step = .enterNumber
        await onUpdateBackendEnvironment(mode, liveBaseURLString)
        haptics.impactLight()
        if mode == .live && !hasLiveSession() {
            onRequireReauth()
        }
    }

    func applyLiveBaseURL() async {
        errorMessage = nil
        let trimmed = liveBaseURLString.trimmingCharacters(in: .whitespacesAndNewlines)
        let normalized = trimmed.isEmpty ? "http://127.0.0.1:8000" : trimmed
        liveBaseURLString = normalized
        await onUpdateBackendEnvironment(backendMode, normalized)
        haptics.impactLight()
    }

    func sendCode() async {
        isLoading = true
        errorMessage = nil
        defer { isLoading = false }

        do {
            let challenge = try await verifyUseCase.start(rawInput: nationalNumberInput)
            let formatted = GermanPhoneNumber(validatedE164: challenge.e164).formattedDisplay
            step = .enterCode(requestId: challenge.requestId, formattedE164: formatted)
            otpCodeInput = ""
            haptics.notifySuccess()
            startResendCountdown()
        } catch {
            haptics.notifyError()
            errorMessage = error.localizedDescription
        }
    }

    func verifyCode(onVerified: (User) -> Void) async {
        guard case .enterCode(let requestId, _) = step else { return }
        isLoading = true
        errorMessage = nil
        defer { isLoading = false }

        do {
            let user = try await verifyUseCase.verify(requestId: requestId, code: otpCodeInput)
            countdownTask?.cancel()
            haptics.notifySuccess()
            onVerified(user)
        } catch {
            haptics.notifyError()
            errorMessage = error.localizedDescription
        }
    }

    func changeNumber() {
        countdownTask?.cancel()
        resendRemainingSeconds = 0
        otpCodeInput = ""
        errorMessage = nil
        step = .enterNumber
    }

    private func startResendCountdown() {
        countdownTask?.cancel()
        resendRemainingSeconds = 45
        countdownTask = Task { [weak self] in
            while let self, self.resendRemainingSeconds > 0, !Task.isCancelled {
                try? await Task.sleep(for: .seconds(1))
                if !Task.isCancelled && self.resendRemainingSeconds > 0 {
                    self.resendRemainingSeconds -= 1
                }
            }
        }
    }
}

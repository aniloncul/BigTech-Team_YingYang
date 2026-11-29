import Foundation
import Observation

@Observable
final class OnboardingViewModel {
    let steps = OnboardingStep.defaultSteps
    var currentStepIndex: Int = 0
    var transcriptConsentGranted: Bool
    var isSubmitting: Bool = false
    var errorMessage: String?

    private let updateConsentUseCase: UpdatePrivacyConsentUseCase
    private var preferences: any UserPreferencesStoreProtocol

    init(
        updateConsentUseCase: UpdatePrivacyConsentUseCase,
        preferences: any UserPreferencesStoreProtocol
    ) {
        self.updateConsentUseCase = updateConsentUseCase
        self.preferences = preferences
        self.transcriptConsentGranted = preferences.transcriptConsentGranted
    }

    var currentStep: OnboardingStep {
        steps[currentStepIndex]
    }

    var isLastStep: Bool {
        currentStepIndex == steps.count - 1
    }

    func nextStep() {
        guard currentStepIndex + 1 < steps.count else { return }
        currentStepIndex += 1
    }

    func previousStep() {
        guard currentStepIndex > 0 else { return }
        currentStepIndex -= 1
    }

    func completeOnboarding(onCompleted: () -> Void) async {
        isSubmitting = true
        errorMessage = nil
        defer { isSubmitting = false }

        preferences.transcriptConsentGranted = transcriptConsentGranted
        preferences.hasCompletedOnboarding = true
        _ = try? await updateConsentUseCase.execute(
            type: .transcriptStorage,
            granted: transcriptConsentGranted
        )
        onCompleted()
    }
}

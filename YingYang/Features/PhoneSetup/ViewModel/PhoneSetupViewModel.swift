import Foundation
import Observation

@MainActor
@Observable
final class PhoneSetupViewModel {
    let display = PhoneSetupDisplayModel.backroomsDefault
    var countryCode: String
    var phoneNumber: String
    var isSubmitting: Bool = false
    var statusNotice: String?

    private let store: BackroomsSessionStore

    init(store: BackroomsSessionStore) {
        self.store = store
        self.countryCode = store.countryCode
        self.phoneNumber = store.phoneNumber
    }

    var isPhoneValid: Bool {
        BackroomsPhoneFormatting.isValidNationalNumber(phoneNumber)
    }

    func continueSetup(onCompleted: () -> Void) async {
        guard isPhoneValid else { return }
        isSubmitting = true
        statusNotice = nil
        defer { isSubmitting = false }

        do {
            try await store.savePhoneSetup(countryCode: countryCode, phoneNumber: phoneNumber)
            onCompleted()
        } catch {
            // Keep onboarding frictionless if Live FastAPI server is offline; user can adjust backend in Settings.
            store.completeLocalPhoneSetup(countryCode: countryCode, phoneNumber: phoneNumber)
            onCompleted()
        }
    }
}

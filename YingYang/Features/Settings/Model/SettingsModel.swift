import Foundation

struct SettingsAccountSummary: Equatable {
    var displayName: String
    var email: String
    var verifiedPhoneDisplay: String
}

struct BackroomsSettingsDraft: Equatable {
    var countryCode: String
    var phoneNumber: String

    var isValid: Bool {
        BackroomsPhoneFormatting.isValidNationalNumber(phoneNumber)
    }
}

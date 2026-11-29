import Foundation

enum PhoneVerificationStep: Equatable {
    case enterNumber
    case enterCode(requestId: String, formattedE164: String)
}

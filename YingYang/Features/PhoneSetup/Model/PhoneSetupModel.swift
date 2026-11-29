import Foundation

struct PhoneSetupDisplayModel: Equatable {
    let hudLeftText: String
    let hudRightText: String
    let title: String
    let body: String
    let fieldLabel: String
    let helperText: String
    let ctaTitle: String
    let disabledHint: String

    static let backroomsDefault = PhoneSetupDisplayModel(
        hudLeftText: "REGISTER YOUR LINE TO ESCAPE",
        hudRightText: "STEP 1/1",
        title: "WHERE SHOULD WE CALL YOU?",
        body: "Enter your phone number once. When you are trapped in a room, your AI caller rings your real phone.",
        fieldLabel: "TARGET LINE // PHONE NUMBER",
        helperText: "Used only for calls you schedule. Editable anytime in Settings.",
        ctaTitle: "[ CONTINUE → ]",
        disabledHint: "DISABLED UNTIL VALID NUMBER ENTERED"
    )
}

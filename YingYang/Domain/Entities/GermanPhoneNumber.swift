import Foundation

nonisolated struct GermanPhoneNumber: Equatable, Hashable, Codable, Sendable {
    let e164: String

    init?(rawInput: String) {
        let normalized = Self.normalizeToE164(rawInput)
        guard Self.isValidGermanMobileE164(normalized) else {
            return nil
        }
        self.e164 = normalized
    }

    init(validatedE164: String) {
        self.e164 = validatedE164
    }

    var nationalDigits: String {
        if e164.hasPrefix("+49") {
            return String(e164.dropFirst(3))
        }
        return e164
    }

    var formattedDisplay: String {
        let national = nationalDigits
        guard national.count >= 6 else { return e164 }
        let prefix = national.prefix(3)
        let rest = national.dropFirst(3)
        return "+49 \(prefix) \(rest)"
    }

    var maskedDisplay: String {
        let national = nationalDigits
        guard national.count > 4 else { return e164 }
        let prefix = national.prefix(3)
        let suffix = national.suffix(2)
        return "+49 \(prefix) •••• \(suffix)"
    }

    static func normalizeToE164(_ rawInput: String) -> String {
        let stripped = rawInput
            .trimmingCharacters(in: .whitespacesAndNewlines)
            .replacingOccurrences(of: " ", with: "")
            .replacingOccurrences(of: "-", with: "")
            .replacingOccurrences(of: "(", with: "")
            .replacingOccurrences(of: ")", with: "")

        if stripped.hasPrefix("0049") {
            let remainder = String(stripped.dropFirst(4))
            return "+49" + (remainder.hasPrefix("0") ? String(remainder.dropFirst()) : remainder)
        }
        if stripped.hasPrefix("+49") {
            let remainder = String(stripped.dropFirst(3))
            return "+49" + (remainder.hasPrefix("0") ? String(remainder.dropFirst()) : remainder)
        }
        if stripped.hasPrefix("49") && stripped.count >= 11 {
            let remainder = String(stripped.dropFirst(2))
            return "+49" + (remainder.hasPrefix("0") ? String(remainder.dropFirst()) : remainder)
        }
        if stripped.hasPrefix("0") {
            return "+49" + String(stripped.dropFirst())
        }
        return "+49" + stripped
    }

    static func isValidGermanMobileE164(_ e164: String) -> Bool {
        // German mobile numbers in E.164: +49 followed by 15x, 16x, or 17x and 7-10 more digits.
        let pattern = #"^\+491[567]\d{7,10}$"#
        return e164.range(of: pattern, options: .regularExpression) != nil
    }

    static func validate(_ rawInput: String) -> Result<GermanPhoneNumber, AppError> {
        let cleaned = rawInput.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !cleaned.isEmpty else {
            return .failure(.validation("Enter your German mobile number."))
        }
        guard let parsed = GermanPhoneNumber(rawInput: cleaned) else {
            return .failure(.validation("Enter a valid German (+49) mobile number, e.g. 176 12345678."))
        }
        return .success(parsed)
    }
}

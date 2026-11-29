import Foundation

struct EscapeDelayOption: Identifiable, Equatable {
    let seconds: Int
    let label: String
    let subtitle: String

    var id: Int { seconds }

    static let options: [EscapeDelayOption] = [
        EscapeDelayOption(seconds: 0, label: "Now (0s)", subtitle: "Immediate ring"),
        EscapeDelayOption(seconds: 30, label: "30s", subtitle: "Quick prep"),
        EscapeDelayOption(seconds: 60, label: "60s", subtitle: "1 minute"),
        EscapeDelayOption(seconds: 120, label: "120s", subtitle: "2 minutes")
    ]

    static let suggestedGermanCities: [String] = [
        "Berlin", "Munich", "Hamburg", "Frankfurt", "Cologne"
    ]
}

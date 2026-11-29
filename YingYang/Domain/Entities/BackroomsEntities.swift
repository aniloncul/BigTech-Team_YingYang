import Foundation

nonisolated enum CallerGender: String, CaseIterable, Identifiable, Codable, Sendable {
    case female  = "FEMALE"
    case male    = "MALE"
    case neutral = "NEUTRAL"

    var id: String { rawValue }
}

nonisolated enum CallerAge: String, CaseIterable, Identifiable, Codable, Sendable {
    case twenties  = "20S"
    case thirties  = "30S"
    case forties   = "40S"
    case fiftiesUp = "50S+"

    var id: String { rawValue }

    var metaTagLabel: String {
        switch self {
        case .twenties: "20S"
        case .thirties: "30S"
        case .forties: "40S"
        case .fiftiesUp: "50S"
        }
    }
}

nonisolated enum VoiceUrgency: String, CaseIterable, Identifiable, Codable, Sendable {
    case panicked = "PANICKED"
    case rushed   = "RUSHED"
    case frantic  = "FRANTIC"
    case urgent   = "URGENT"
    case worried  = "WORRIED"

    var id: String { rawValue }

    var shortSubtitle: String {
        switch self {
        case .panicked: "BREATHLESS"
        case .rushed: "FAST · TENSE"
        case .frantic: "HIGH STRESS"
        case .urgent: "STERN · DIRECT"
        case .worried: "ANXIOUS · QUICK"
        }
    }

    var previewLine: String {
        switch self {
        case .panicked: "Oh my god, pick up — I need you outside right now!"
        case .rushed: "Hey, sorry to interrupt, I am downstairs — come out for two minutes."
        case .frantic: "Please step out immediately, everything is falling apart!"
        case .urgent: "Sorry to cut in, we have an urgent blocker and need you on a call now."
        case .worried: "Hey honey, sorry to bother you — can you step outside for a second?"
        }
    }

    /// Primary horizontal carousel options (Figma order: PANICKED, RUSHED, FRANTIC, URGENT, plus WORRIED)
    static let carouselOptions: [VoiceUrgency] = [.panicked, .rushed, .frantic, .urgent, .worried]
}

nonisolated enum CallDelayPreset: String, CaseIterable, Identifiable, Sendable {
    case tenSeconds = "10S"
    case oneMin     = "1 MIN"
    case fiveMin    = "5 MIN"
    case fifteenMin = "15 MIN"
    case thirtyMin  = "30 MIN"

    var id: String { rawValue }

    var seconds: Int {
        switch self {
        case .tenSeconds: 10
        case .oneMin: 60
        case .fiveMin: 300
        case .fifteenMin: 900
        case .thirtyMin: 1800
        }
    }
}

nonisolated struct BackroomsCaller: Identifiable, Codable, Hashable, Sendable {
    var id: String
    var name: String
    var gender: CallerGender
    var age: CallerAge
    var voice: VoiceUrgency
    var motivation: String

    init(
        id: String = UUID().uuidString,
        name: String,
        gender: CallerGender,
        age: CallerAge,
        voice: VoiceUrgency,
        motivation: String
    ) {
        self.id = id
        self.name = name
        self.gender = gender
        self.age = age
        self.voice = voice
        self.motivation = motivation
    }

    var voiceMetaTag: String {
        "\(gender.rawValue) · \(age.metaTagLabel) · \(voice.rawValue)"
    }

    var genderAgeTag: String {
        "\(gender.rawValue) · \(age.metaTagLabel)"
    }

    static let defaultCallers: [BackroomsCaller] = [
        BackroomsCaller(
            id: "seed-mom",
            name: "MOM",
            gender: .female,
            age: .fiftiesUp,
            voice: .worried,
            motivation: "Dog ate something off the counter — come over now"
        ),
        BackroomsCaller(
            id: "seed-chloe",
            name: "CHLOE (ROOMMATE)",
            gender: .female,
            age: .twenties,
            voice: .panicked,
            motivation: "Locked myself out in pajamas with melting groceries"
        ),
        BackroomsCaller(
            id: "seed-marcus",
            name: "MARCUS (BOSS)",
            gender: .male,
            age: .forties,
            voice: .urgent,
            motivation: "Client deck broke — need you on a call in 10 mins"
        ),
        BackroomsCaller(
            id: "seed-dave",
            name: "DAVE (DELIVERY)",
            gender: .male,
            age: .thirties,
            voice: .rushed,
            motivation: "Downstairs with your couch — 10 mins to sign"
        ),
    ]
}

nonisolated struct ExitCallScheduleResult: Equatable, Sendable {
    let callId: String
    let callerFromNumber: String?
}

nonisolated struct ScheduledExitCall: Identifiable, Equatable, Sendable {
    let id: String
    let caller: BackroomsCaller
    let totalSeconds: Int
    let fireDate: Date
    var backendStatus: String = "scheduled"
    var callerIDDisplayName: String? = nil
}

import Foundation
import Observation

// MARK: - Domain Enums (Type-safe, CaseIterable)

enum CallerGender: String, CaseIterable, Identifiable, Codable {
    case female  = "FEMALE"
    case male    = "MALE"
    case neutral = "NEUTRAL"
    var id: String { rawValue }
}

enum CallerAge: String, CaseIterable, Identifiable, Codable {
    case twenties  = "20S"
    case thirties  = "30S"
    case forties   = "40S"
    case fiftiesUp = "50S+"
    var id: String { rawValue }
}

enum VoiceUrgency: String, CaseIterable, Identifiable, Codable {
    case panicked = "PANICKED"
    case rushed   = "RUSHED"
    case frantic  = "FRANTIC"
    case urgent   = "URGENT"
    case worried  = "WORRIED"

    var id: String { rawValue }

    var shortSubtitle: String {
        switch self {
        case .panicked: return "BREATHLESS"
        case .rushed:   return "FAST · TENSE"
        case .frantic:  return "HIGH STRESS"
        case .urgent:   return "STERN · DIRECT"
        case .worried:  return "ANXIOUS · QUICK"
        }
    }

    /// 4 primary voices shown in the Create/Edit horizontal carousel
    static let carouselOptions: [VoiceUrgency] = [.panicked, .rushed, .frantic, .urgent]
}

enum CallDelay: String, CaseIterable, Identifiable {
    case tenSeconds = "10S"     // Live stage demo preset
    case oneMin     = "1 MIN"
    case fiveMin    = "5 MIN"
    case fifteenMin = "15 MIN"
    case thirtyMin  = "30 MIN"

    var id: String { rawValue }

    var seconds: Int {
        switch self {
        case .tenSeconds: return 10
        case .oneMin:     return 60
        case .fiveMin:    return 300
        case .fifteenMin: return 900
        case .thirtyMin:  return 1800
        }
    }
}

// MARK: - Persona & Active Call Models

struct Persona: Identifiable, Codable, Hashable {
    var id: UUID = UUID()
    var name: String
    var gender: CallerGender
    var age: CallerAge
    var voice: VoiceUrgency
    var motivation: String

    var voiceMetaTag: String {
        "\(gender.rawValue) · \(age.rawValue) · \(voice.rawValue)"
    }
}

struct ScheduledExitCall: Identifiable {
    let id: String              // Returned by Vonage backend so it can be canceled
    let persona: Persona
    let totalSeconds: Int
    let fireDate: Date
}

// MARK: - Backend Contract (Plug your Vonage + Voice Preview API here)

protocol BackroomsBackendProtocol: Sendable {
    func playVoicePreview(voice: VoiceUrgency, gender: CallerGender, age: CallerAge) async
    func stopVoicePreview()
    func scheduleCall(persona: Persona, delaySeconds: Int, targetPhone: String) async throws -> String
    func cancelCall(callId: String) async throws
}

/// Drop-in mock backend so all 6 screens work immediately in Simulator / Previews.
final class MockBackroomsBackend: BackroomsBackendProtocol, @unchecked Sendable {
    func playVoicePreview(voice: VoiceUrgency, gender: CallerGender, age: CallerAge) async {
        // TODO: Play short pre-recorded or TTS sample for (voice, gender, age)
        try? await Task.sleep(for: .seconds(2))
    }

    func stopVoicePreview() {
        // TODO: Stop AVAudioPlayer
    }

    func scheduleCall(persona: Persona, delaySeconds: Int, targetPhone: String) async throws -> String {
        // TODO: POST /api/calls/schedule with { name, gender, age, voice, motivation, delaySeconds, targetPhone }
        return UUID().uuidString
    }

    func cancelCall(callId: String) async throws {
        // TODO: POST /api/calls/\(callId)/cancel
    }
}

// MARK: - Root Observable Store

@Observable
@MainActor
final class BackroomsStore {
    var countryCode: String = "+49"
    var phoneNumber: String = ""
    var hasCompletedSetup: Bool = false

    var personas: [Persona] = [
        Persona(
            name: "MOM",
            gender: .female,
            age: .fiftiesUp,
            voice: .worried,
            motivation: "Dog ate something off the counter — come over now"
        ),
        Persona(
            name: "CHLOE (ROOMMATE)",
            gender: .female,
            age: .twenties,
            voice: .panicked,
            motivation: "Locked myself out in pajamas with melting groceries"
        ),
        Persona(
            name: "MARCUS (BOSS)",
            gender: .male,
            age: .forties,
            voice: .urgent,
            motivation: "Client deck broke — need you on a call in 10 mins"
        ),
        Persona(
            name: "DAVE (DELIVERY)",
            gender: .male,
            age: .thirties,
            voice: .rushed,
            motivation: "Downstairs with your couch — 10 mins to sign"
        ),
    ]

    var activeCall: ScheduledExitCall?
    var playingVoicePreview: VoiceUrgency?

    let backend: BackroomsBackendProtocol

    init(backend: BackroomsBackendProtocol = MockBackroomsBackend()) {
        self.backend = backend
    }

    var fullPhoneNumber: String {
        "\(countryCode)\(phoneNumber.filter(\.isNumber))"
    }

    var isPhoneValid: Bool {
        phoneNumber.filter(\.isNumber).count >= 7
    }

    func levelLabel(for index: Int) -> String {
        String(format: "LVL %02d", index + 1)
    }

    func savePersona(_ persona: Persona) {
        if let idx = personas.firstIndex(where: { $0.id == persona.id }) {
            personas[idx] = persona
        } else {
            personas.append(persona)
        }
    }

    func deletePersona(_ persona: Persona) {
        personas.removeAll { $0.id == persona.id }
    }

    @MainActor
    func toggleVoicePreview(_ voice: VoiceUrgency, gender: CallerGender, age: CallerAge) {
        if playingVoicePreview == voice {
            backend.stopVoicePreview()
            playingVoicePreview = nil
            return
        }
        backend.stopVoicePreview()
        playingVoicePreview = voice
        Task {
            await backend.playVoicePreview(voice: voice, gender: gender, age: age)
            if playingVoicePreview == voice {
                playingVoicePreview = nil
            }
        }
    }

    @MainActor
    func triggerExitCall(persona: Persona, delaySeconds: Int) async {
        do {
            let callId = try await backend.scheduleCall(
                persona: persona,
                delaySeconds: delaySeconds,
                targetPhone: fullPhoneNumber
            )
            activeCall = ScheduledExitCall(
                id: callId,
                persona: persona,
                totalSeconds: delaySeconds,
                fireDate: Date().addingTimeInterval(TimeInterval(delaySeconds))
            )
        } catch {
            // Surface error banner if needed
        }
    }

    @MainActor
    func abortActiveCall() async {
        guard let current = activeCall else { return }
        activeCall = nil
        try? await backend.cancelCall(callId: current.id)
    }
}

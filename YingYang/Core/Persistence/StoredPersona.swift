import Foundation
import SwiftData

@Model
nonisolated final class StoredPersona {
    @Attribute(.unique) var id: String
    var name: String
    var genderRaw: String
    var ageRaw: String
    var voiceRaw: String
    var motivation: String
    var sortOrder: Int
    var isPendingSync: Bool
    var createdAt: Date
    var updatedAt: Date

    init(
        id: String,
        name: String,
        genderRaw: String,
        ageRaw: String,
        voiceRaw: String,
        motivation: String,
        sortOrder: Int,
        isPendingSync: Bool = false,
        createdAt: Date = Date(),
        updatedAt: Date = Date()
    ) {
        self.id = id
        self.name = name
        self.genderRaw = genderRaw
        self.ageRaw = ageRaw
        self.voiceRaw = voiceRaw
        self.motivation = motivation
        self.sortOrder = sortOrder
        self.isPendingSync = isPendingSync
        self.createdAt = createdAt
        self.updatedAt = updatedAt
    }

    convenience init(
        from caller: BackroomsCaller,
        sortOrder: Int,
        isPendingSync: Bool = false,
        now: Date = Date()
    ) {
        self.init(
            id: caller.id,
            name: caller.name,
            genderRaw: caller.gender.rawValue,
            ageRaw: caller.age.rawValue,
            voiceRaw: caller.voice.rawValue,
            motivation: caller.motivation,
            sortOrder: sortOrder,
            isPendingSync: isPendingSync,
            createdAt: now,
            updatedAt: now
        )
    }

    func apply(
        _ caller: BackroomsCaller,
        sortOrder: Int? = nil,
        isPendingSync: Bool,
        now: Date = Date()
    ) {
        self.name = caller.name
        self.genderRaw = caller.gender.rawValue
        self.ageRaw = caller.age.rawValue
        self.voiceRaw = caller.voice.rawValue
        self.motivation = caller.motivation
        if let sortOrder {
            self.sortOrder = sortOrder
        }
        self.isPendingSync = isPendingSync
        self.updatedAt = now
    }

    func toDomain() -> BackroomsCaller {
        BackroomsCaller(
            id: id,
            name: name,
            gender: CallerGender(rawValue: genderRaw.uppercased()) ?? .female,
            age: CallerAge(rawValue: ageRaw.uppercased()) ?? .twenties,
            voice: VoiceUrgency(rawValue: voiceRaw.uppercased()) ?? .panicked,
            motivation: motivation
        )
    }
}

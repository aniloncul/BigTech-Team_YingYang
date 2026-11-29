import Foundation

struct CallerEditorDraft: Equatable {
    var name: String
    var gender: CallerGender
    var age: CallerAge
    var voice: VoiceUrgency
    var motivation: String

    var canSave: Bool {
        !name.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty &&
        !motivation.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }
}

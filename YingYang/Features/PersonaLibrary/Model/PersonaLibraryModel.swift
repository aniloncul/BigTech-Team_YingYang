import Foundation

struct PersonaLibraryRowItem: Identifiable, Equatable {
    let id: String
    let levelLabel: String
    let caller: BackroomsCaller
}

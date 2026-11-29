import Foundation

nonisolated enum VoiceLanguage: String, CaseIterable, Codable, Identifiable, Sendable {
    case en
    case de
    case fr
    case pt
    case es

    var id: String { rawValue }

    var englishName: String {
        switch self {
        case .en: "English"
        case .de: "German"
        case .fr: "French"
        case .pt: "Portuguese"
        case .es: "Spanish"
        }
    }

    var isoBadge: String {
        rawValue.uppercased()
    }

    var nativeGreeting: String {
        switch self {
        case .en: "Hey, sorry to interrupt — can you step out for a minute?"
        case .de: "Hey, tut mir leid zu stören — kannst du kurz rausgehen?"
        case .fr: "Salut, désolé de te déranger — tu peux sortir une minute ?"
        case .pt: "Oi, desculpa incomodar — você pode sair um minutinho?"
        case .es: "Oye, perdón por molestar — ¿puedes salir un minuto?"
        }
    }

    var gradiumRegionNote: String {
        "Gradium EU · Frankfurt"
    }
}

import Foundation

enum ScheduleDelaySelection: Equatable {
    case preset(CallDelayPreset)
    case custom(seconds: Int)

    var totalSeconds: Int {
        switch self {
        case .preset(let preset): preset.seconds
        case .custom(let seconds): max(5, min(3600, seconds))
        }
    }

    var isTenSecondDemo: Bool {
        if case .preset(.tenSeconds) = self { return true }
        return false
    }

    var isCustom: Bool {
        if case .custom = self { return true }
        return false
    }

    var formattedDuration: String {
        let s = totalSeconds
        let mins = s / 60
        let secs = s % 60
        return String(format: "%02d:%02d", mins, secs)
    }
}

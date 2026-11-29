import Foundation

struct CountdownSnapshot: Equatable {
    let remainingSeconds: Int
    let progress: Double
    let formattedMMSS: String
    let isRinging: Bool

    static func make(call: ScheduledExitCall, at date: Date) -> CountdownSnapshot {
        let remaining = max(0, Int(ceil(call.fireDate.timeIntervalSince(date))))
        let progress = call.totalSeconds > 0 ? Double(remaining) / Double(call.totalSeconds) : 0
        let formatted = String(format: "%02d:%02d", remaining / 60, remaining % 60)
        return CountdownSnapshot(
            remainingSeconds: remaining,
            progress: progress,
            formattedMMSS: formatted,
            isRinging: remaining == 0
        )
    }
}

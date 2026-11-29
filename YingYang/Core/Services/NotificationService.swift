import Foundation
import UserNotifications

nonisolated protocol NotificationServiceProtocol: Sendable {
    func requestAuthorizationIfNeeded() async -> Bool
    func scheduleCountdownReminder(callId: String, delaySeconds: Int, personaName: String) async
    func scheduleMissedCallRetry(callId: String) async
    func cancelCallNotifications(callId: String) async
}

nonisolated final class NotificationService: NotificationServiceProtocol, @unchecked Sendable {
    private let logger: LoggerService

    init(logger: LoggerService) {
        self.logger = logger
    }

    func requestAuthorizationIfNeeded() async -> Bool {
        let center = UNUserNotificationCenter.current()
        do {
            return try await center.requestAuthorization(options: [.alert, .sound, .badge])
        } catch {
            logger.warning("Local notification permission declined: \(error.localizedDescription)")
            return false
        }
    }

    func scheduleCountdownReminder(callId: String, delaySeconds: Int, personaName: String) async {
        guard delaySeconds >= 10 else { return }
        _ = await requestAuthorizationIfNeeded()

        let content = UNMutableNotificationContent()
        content.title = "Lifeline Call Incoming Soon"
        content.body = "\(personaName) will ring your +49 number in a few seconds."
        content.sound = .default

        let triggerDelay = max(2, delaySeconds - 3)
        let trigger = UNTimeIntervalNotificationTrigger(timeInterval: TimeInterval(triggerDelay), repeats: false)
        let request = UNNotificationRequest(
            identifier: "lifeline.countdown.\(callId)",
            content: content,
            trigger: trigger
        )

        do {
            try await UNUserNotificationCenter.current().add(request)
        } catch {
            logger.warning("Failed to schedule countdown notification: \(error.localizedDescription)")
        }
    }

    func scheduleMissedCallRetry(callId: String) async {
        let content = UNMutableNotificationContent()
        content.title = "Missed Escape Call"
        content.body = "Tap to re-trigger your Lifeline escape call immediately."
        content.sound = .default

        let trigger = UNTimeIntervalNotificationTrigger(timeInterval: 5, repeats: false)
        let request = UNNotificationRequest(
            identifier: "lifeline.retry.\(callId)",
            content: content,
            trigger: trigger
        )
        try? await UNUserNotificationCenter.current().add(request)
    }

    func cancelCallNotifications(callId: String) async {
        let identifiers = [
            "lifeline.countdown.\(callId)",
            "lifeline.retry.\(callId)"
        ]
        UNUserNotificationCenter.current().removePendingNotificationRequests(withIdentifiers: identifiers)
    }
}

import Foundation
import Observation

@Observable
final class ActiveCallViewModel {
    var call: EscapeCall
    var events: [CallStreamEvent] = []
    var liveMessage: String = "Initializing EU escape call pipeline..."
    var isCancelling: Bool = false
    var errorMessage: String?

    private let streamUseCase: StreamActiveCallUseCase
    private let triggerUseCase: TriggerEscapeCallUseCase
    private let notificationService: any NotificationServiceProtocol
    private let haptics: any HapticsServiceProtocol
    private var streamTask: Task<Void, Never>?

    init(
        initialCall: EscapeCall,
        streamUseCase: StreamActiveCallUseCase,
        triggerUseCase: TriggerEscapeCallUseCase,
        notificationService: any NotificationServiceProtocol,
        haptics: any HapticsServiceProtocol
    ) {
        self.call = initialCall
        self.streamUseCase = streamUseCase
        self.triggerUseCase = triggerUseCase
        self.notificationService = notificationService
        self.haptics = haptics
    }

    var timelineSteps: [CallTimelineStep] {
        let pipeline = CallTimelineStep.orderedPipeline
        let currentIndex = pipeline.firstIndex(where: { $0.0 == call.status }) ?? 0

        return pipeline.enumerated().map { index, item in
            let isTerminalSuccess = call.status == .completed
            let isDone = isTerminalSuccess ? true : (index < currentIndex)
            let isCurrent = !isTerminalSuccess && index == currentIndex && call.status != .cancelled && call.status != .failed
            return CallTimelineStep(
                status: item.0,
                title: item.1,
                subtitle: item.2,
                isCompleted: isDone,
                isCurrent: isCurrent
            )
        }
    }

    func startStreaming() {
        guard streamTask == nil else { return }
        streamTask = Task { [weak self] in
            guard let self else { return }
            let stream = streamUseCase.stream(callId: call.id)
            do {
                for try await event in stream {
                    self.apply(event: event)
                }
            } catch is CancellationError {
                return
            } catch {
                self.errorMessage = error.localizedDescription
            }
        }
    }

    func stopStreaming() {
        streamTask?.cancel()
        streamTask = nil
    }

    func cancelCall() async {
        guard call.status.isCancellable else { return }
        isCancelling = true
        errorMessage = nil
        defer { isCancelling = false }

        do {
            let cancelled = try await triggerUseCase.cancel(callId: call.id)
            call = cancelled
            liveMessage = "Escape call cancelled before pickup."
            await notificationService.cancelCallNotifications(callId: call.id)
            stopStreaming()
            haptics.notifyWarning()
        } catch {
            haptics.notifyError()
            errorMessage = error.localizedDescription
        }
    }

    private func apply(event: CallStreamEvent) {
        events.append(event)
        liveMessage = event.message

        var updatedTurns = call.transcriptTurns
        if let turn = event.transcriptTurn, !updatedTurns.contains(where: { $0.id == turn.id }) {
            updatedTurns.append(turn)
        }

        call = EscapeCall(
            id: call.id,
            personaId: call.personaId,
            personaName: call.personaName,
            scenarioId: call.scenarioId,
            scenarioTitle: call.scenarioTitle,
            language: call.language,
            targetPhoneE164: call.targetPhoneE164,
            delaySeconds: call.delaySeconds,
            city: call.city,
            contextNote: call.contextNote,
            status: event.status,
            alibi: event.alibi ?? call.alibi,
            latency: event.latency ?? call.latency,
            transcriptTurns: updatedTurns,
            transcriptStored: call.transcriptStored,
            createdAt: call.createdAt,
            endedAt: event.status.isActive ? nil : Date(),
            durationSeconds: call.durationSeconds
        )

        if event.status == .ringing {
            haptics.impactMedium()
        } else if event.status == .connected {
            haptics.notifySuccess()
        }
    }
}

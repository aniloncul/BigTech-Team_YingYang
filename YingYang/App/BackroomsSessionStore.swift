import Foundation
import Observation
import SwiftData
import UIKit

nonisolated struct PreparedExitCall: Equatable, Sendable {
    let callId: String
    let syncedCallerName: String?
}

@MainActor
@Observable
final class BackroomsSessionStore {
    var countryCode: String
    var phoneNumber: String
    var hasCompletedSetup: Bool
    var callers: [BackroomsCaller]
    var personaStateVersion: Int = 0
    var activeExitCall: ScheduledExitCall?
    var loadingVoicePreview: VoiceUrgency?
    var playingVoicePreview: VoiceUrgency?
    var isSyncingCallers: Bool = false
    var lastErrorMessage: String?

    var isCallerIDSyncEnabled: Bool
    var callerIDAuthorizationState: CallerContactAuthorizationState
    var callerLinePhoneNumber: String?
    var lastSyncedCallerName: String?
    var hasManagedCallerContact: Bool

    @ObservationIgnored private let repository: any BackroomsRepository
    @ObservationIgnored private let personaStore: any PersonaPersistenceStoreProtocol
    @ObservationIgnored private let preferences: any UserPreferencesStoreProtocol
    @ObservationIgnored private let voicePreviewService: VoicePreviewAudioService
    @ObservationIgnored private let callerContactSyncService: any CallerContactSyncServiceProtocol
    @ObservationIgnored private let haptics: any HapticsServiceProtocol
    @ObservationIgnored private let logger: LoggerService?
    @ObservationIgnored private var previewTask: Task<Void, Never>?
    @ObservationIgnored nonisolated(unsafe) private var modelContextObserver: (any NSObjectProtocol)?

    static var systemSettingsURL: URL? {
        URL(string: UIApplication.openSettingsURLString)
    }

    init(
        repository: any BackroomsRepository,
        personaStore: any PersonaPersistenceStoreProtocol,
        preferences: any UserPreferencesStoreProtocol,
        voicePreviewService: VoicePreviewAudioService,
        callerContactSyncService: any CallerContactSyncServiceProtocol,
        haptics: any HapticsServiceProtocol,
        logger: LoggerService? = nil
    ) {
        self.repository = repository
        self.personaStore = personaStore
        self.preferences = preferences
        self.voicePreviewService = voicePreviewService
        self.callerContactSyncService = callerContactSyncService
        self.haptics = haptics
        self.logger = logger

        self.countryCode = preferences.backroomsCountryCode
        self.phoneNumber = preferences.backroomsPhoneNumber
        self.hasCompletedSetup = preferences.backroomsCompletedSetup
        self.callers = personaStore.seedIfNeeded(legacyCallers: preferences.loadLocalCallers())

        self.isCallerIDSyncEnabled = preferences.callerIDSyncEnabled
        self.callerIDAuthorizationState = callerContactSyncService.authorizationState()
        self.callerLinePhoneNumber = preferences.callerLinePhoneNumber
        self.lastSyncedCallerName = callerContactSyncService.lastSyncedName
        self.hasManagedCallerContact = callerContactSyncService.hasManagedContact

        self.modelContextObserver = NotificationCenter.default.addObserver(
            forName: ModelContext.didSave,
            object: nil,
            queue: .main
        ) { [weak self] _ in
            Task { @MainActor [weak self] in
                self?.syncCallersFromSwiftDataIfChanged()
            }
        }
    }

    deinit {
        if let observer = modelContextObserver {
            NotificationCenter.default.removeObserver(observer)
        }
    }

    var fullTargetPhoneE164: String {
        BackroomsPhoneFormatting.normalizeE164(countryCode: countryCode, nationalNumber: phoneNumber)
    }

    var isPhoneValid: Bool {
        BackroomsPhoneFormatting.isValidNationalNumber(phoneNumber)
    }

    func levelLabel(for index: Int) -> String {
        String(format: "LVL %02d", index + 1)
    }

    func levelLabel(for caller: BackroomsCaller) -> String {
        let idx = callers.firstIndex(where: { $0.id == caller.id }) ?? 0
        return levelLabel(for: idx)
    }

    func savePhoneSetup(countryCode: String, phoneNumber: String) async throws {
        self.countryCode = countryCode
        self.phoneNumber = phoneNumber
        preferences.backroomsCountryCode = countryCode
        preferences.backroomsPhoneNumber = phoneNumber
        preferences.backroomsCompletedSetup = true

        do {
            _ = try await repository.saveTargetPhone(countryCode: countryCode, nationalNumber: phoneNumber)
            lastErrorMessage = nil
        } catch {
            // Keep local setup usable if Live server is temporarily unreachable, while surfacing notice.
            lastErrorMessage = error.localizedDescription
            refreshCallerIDStatus()
            throw error
        }
        hasCompletedSetup = true
        refreshCallerIDStatus()
        haptics.notifySuccess()
    }

    func completeLocalPhoneSetup(countryCode: String, phoneNumber: String) {
        self.countryCode = countryCode
        self.phoneNumber = phoneNumber
        preferences.backroomsCountryCode = countryCode
        preferences.backroomsPhoneNumber = phoneNumber
        preferences.backroomsCompletedSetup = true
        hasCompletedSetup = true
        haptics.notifySuccess()
    }

    private func publishCallersState(_ updated: [BackroomsCaller]) {
        callers = updated
        personaStateVersion &+= 1
    }

    private func syncCallersFromSwiftDataIfChanged() {
        let latest = personaStore.fetchCallers()
        if latest != callers {
            publishCallersState(latest)
        }
    }

    func refreshCallers() async {
        isSyncingCallers = true
        defer { isSyncingCallers = false }
        do {
            let fetched = try await repository.fetchCallers()
            let merged = personaStore.mergeRemoteCallers(fetched)
            publishCallersState(merged)
            lastErrorMessage = nil
        } catch {
            // Preserve SwiftData-persisted personas cleanly when offline or server is unreachable.
            let persisted = personaStore.fetchCallers()
            if persisted != callers {
                publishCallersState(persisted)
            }
            lastErrorMessage = error.localizedDescription
        }
        if callerLinePhoneNumber == nil {
            _ = await refreshCallerLineNumber()
        } else {
            refreshCallerIDStatus()
        }
    }

    func saveCaller(_ caller: BackroomsCaller, isNew: Bool) async {
        // Persist immediately to SwiftData and trigger observable SwiftUI state right away.
        let locallySaved = personaStore.upsertCaller(caller, isPendingSync: true)
        publishCallersState(locallySaved)
        haptics.notifySuccess()

        do {
            let persisted = try await repository.saveCaller(caller, isNew: isNew)
            let reconciled = personaStore.reconcileSyncedCaller(localID: caller.id, synced: persisted)
            publishCallersState(reconciled)
            lastErrorMessage = nil
        } catch {
            lastErrorMessage = error.localizedDescription
        }
    }

    func deleteCaller(_ caller: BackroomsCaller) async {
        let updated = personaStore.deleteCaller(id: caller.id)
        publishCallersState(updated)
        haptics.impactMedium()

        do {
            try await repository.deleteCaller(id: caller.id)
            lastErrorMessage = nil
        } catch {
            lastErrorMessage = error.localizedDescription
        }
    }

    func toggleVoicePreview(
        _ voice: VoiceUrgency,
        gender: CallerGender,
        age: CallerAge,
        callerName: String? = nil,
        motivation: String? = nil
    ) {
        if playingVoicePreview == voice || loadingVoicePreview == voice {
            stopVoicePreview()
            return
        }
        stopVoicePreview()
        loadingVoicePreview = voice
        haptics.impactLight()

        let preferredLanguageCode = preferences.defaultLanguage.rawValue
        previewTask = Task { @MainActor [weak self] in
            guard let self else { return }
            do {
                if let wavData = try await repository.fetchVoicePreviewAudio(
                    voice: voice,
                    gender: gender,
                    age: age,
                    callerName: callerName,
                    motivation: motivation
                ) {
                    guard !Task.isCancelled else { return }
                    loadingVoicePreview = nil
                    playingVoicePreview = voice
                    await voicePreviewService.playAudioData(wavData)
                } else {
                    guard !Task.isCancelled else { return }
                    loadingVoicePreview = nil
                    playingVoicePreview = voice
                    await voicePreviewService.playSimulatedSpeech(
                        voice: voice,
                        gender: gender,
                        age: age,
                        languageCode: preferredLanguageCode
                    )
                }
            } catch {
                guard !Task.isCancelled else { return }
                logger?.error("Live voice preview failed, falling back to local speech: \(error.localizedDescription)")
                loadingVoicePreview = nil
                playingVoicePreview = voice
                await voicePreviewService.playSimulatedSpeech(
                    voice: voice,
                    gender: gender,
                    age: age,
                    languageCode: preferredLanguageCode
                )
            }
            if !Task.isCancelled {
                if loadingVoicePreview == voice {
                    loadingVoicePreview = nil
                }
                if playingVoicePreview == voice {
                    playingVoicePreview = nil
                }
            }
        }
    }

    func stopVoicePreview() {
        previewTask?.cancel()
        previewTask = nil
        voicePreviewService.stop()
        loadingVoicePreview = nil
        playingVoicePreview = nil
    }

    func suggestMotivation(
        gender: CallerGender,
        age: CallerAge,
        voice: VoiceUrgency,
        callerName: String? = nil,
        previousMotivations: [String] = [],
        city: String? = nil,
        includeLocalNews: Bool = true
    ) async -> MotivationSuggestionResult {
        haptics.impactLight()
        do {
            let suggested = try await repository.suggestMotivation(
                gender: gender,
                age: age,
                voice: voice,
                callerName: callerName,
                previousMotivations: previousMotivations,
                city: city,
                includeLocalNews: includeLocalNews
            )
            lastErrorMessage = nil
            return suggested
        } catch {
            logger?.error("Live motivation suggestion failed, using local fallback: \(error.localizedDescription)")
            let fallback = BackroomsFallbackMotivations.suggest(
                gender: gender,
                age: age,
                voice: voice,
                previousMotivations: previousMotivations
            )
            return MotivationSuggestionResult(motivation: fallback, city: city)
        }
    }

    // MARK: - Caller ID Contact Sync

    func refreshCallerIDStatus() {
        isCallerIDSyncEnabled = preferences.callerIDSyncEnabled
        callerIDAuthorizationState = callerContactSyncService.authorizationState()
        callerLinePhoneNumber = preferences.callerLinePhoneNumber
        lastSyncedCallerName = callerContactSyncService.lastSyncedName
        hasManagedCallerContact = callerContactSyncService.hasManagedContact
    }

    @discardableResult
    func refreshCallerLineNumber() async -> String? {
        let number = await repository.fetchCallerLineNumber()
        if let number, !number.isEmpty {
            callerLinePhoneNumber = number
        }
        refreshCallerIDStatus()
        return callerLinePhoneNumber
    }

    func setCallerIDSyncEnabled(_ enabled: Bool) async {
        preferences.callerIDSyncEnabled = enabled
        isCallerIDSyncEnabled = enabled
        haptics.impactLight()

        if enabled {
            if callerContactSyncService.authorizationState() == .notDetermined {
                _ = await callerContactSyncService.requestAuthorization()
            }
            if callerLinePhoneNumber == nil {
                _ = await refreshCallerLineNumber()
            }
        }
        refreshCallerIDStatus()
    }

    func requestCallerIDPermission(previewCallerName: String? = nil) async -> CallerContactAuthorizationState {
        let state = await callerContactSyncService.requestAuthorization()
        callerIDAuthorizationState = state
        if state.canWriteManagedContact {
            let lineNumber: String?
            if let existing = callerLinePhoneNumber, !existing.isEmpty {
                lineNumber = existing
            } else {
                lineNumber = await refreshCallerLineNumber()
            }
            if let lineNumber,
               let name = previewCallerName ?? callers.first?.name,
               !name.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
                _ = await callerContactSyncService.syncCallerContact(
                    personaName: name,
                    phoneNumber: lineNumber,
                    requestPermissionIfNeeded: false
                )
            }
            haptics.notifySuccess()
        }
        refreshCallerIDStatus()
        return state
    }

    func removeManagedCallerContact() async -> Bool {
        let removed = await callerContactSyncService.removeManagedContact()
        if removed {
            haptics.impactMedium()
        }
        refreshCallerIDStatus()
        return removed
    }

    func requestExitCall(caller: BackroomsCaller, delaySeconds: Int) async throws -> PreparedExitCall {
        haptics.impactMedium()

        var syncedPhoneNumber: String?
        var syncedDisplayName: String?

        if isCallerIDSyncEnabled {
            var authState = callerContactSyncService.authorizationState()
            if authState == .notDetermined {
                authState = await callerContactSyncService.requestAuthorization()
            }
            callerIDAuthorizationState = authState

            if authState.canWriteManagedContact,
               let knownLineNumber = callerLinePhoneNumber,
               !knownLineNumber.isEmpty {
                let outcome = await callerContactSyncService.syncCallerContact(
                    personaName: caller.name,
                    phoneNumber: knownLineNumber,
                    requestPermissionIfNeeded: false
                )
                if case .synced(let displayName, let phoneNumber) = outcome {
                    syncedDisplayName = displayName
                    syncedPhoneNumber = phoneNumber
                }
            }
        }

        let receipt = try await repository.scheduleExitCall(
            caller: caller,
            delaySeconds: delaySeconds,
            targetPhone: fullTargetPhoneE164
        )

        let resolvedLineNumber = receipt.callerFromNumber ?? preferences.callerLinePhoneNumber
        if let resolvedLineNumber, !resolvedLineNumber.isEmpty {
            callerLinePhoneNumber = resolvedLineNumber
            if isCallerIDSyncEnabled,
               callerContactSyncService.authorizationState().canWriteManagedContact,
               syncedPhoneNumber != resolvedLineNumber {
                let outcome = await callerContactSyncService.syncCallerContact(
                    personaName: caller.name,
                    phoneNumber: resolvedLineNumber,
                    requestPermissionIfNeeded: false
                )
                if case .synced(let displayName, _) = outcome {
                    syncedDisplayName = displayName
                }
            }
        }

        refreshCallerIDStatus()
        lastErrorMessage = nil
        return PreparedExitCall(callId: receipt.callId, syncedCallerName: syncedDisplayName)
    }

    func presentArmedExitCall(
        callId: String,
        caller: BackroomsCaller,
        delaySeconds: Int,
        callerIDDisplayName: String? = nil
    ) {
        activeExitCall = ScheduledExitCall(
            id: callId,
            caller: caller,
            totalSeconds: delaySeconds,
            fireDate: Date().addingTimeInterval(TimeInterval(delaySeconds)),
            backendStatus: "armed",
            callerIDDisplayName: callerIDDisplayName
        )
    }

    func triggerExitCall(caller: BackroomsCaller, delaySeconds: Int) async throws {
        let prepared = try await requestExitCall(caller: caller, delaySeconds: delaySeconds)
        presentArmedExitCall(
            callId: prepared.callId,
            caller: caller,
            delaySeconds: delaySeconds,
            callerIDDisplayName: prepared.syncedCallerName
        )
    }

    func abortActiveExitCall() async {
        guard let current = activeExitCall else { return }
        activeExitCall = nil
        haptics.notifyWarning()
        try? await repository.cancelExitCall(callId: current.id)
    }

    func finishActiveExitCall() {
        activeExitCall = nil
    }
}

import Foundation
import Observation

@MainActor
@Observable
final class CallerEditorViewModel {
    let existing: BackroomsCaller?
    var draft: CallerEditorDraft
    var isSaving: Bool = false
    var isGeneratingMotivation: Bool = false
    var isScanningLocalNews: Bool = false
    var groundedNewsHeadline: String? = nil
    var groundedNewsCity: String? = nil

    private let store: BackroomsSessionStore
    private var motivationTask: Task<Void, Never>?
    private var motivationHistory: [String] = []
    private var hasUserEditedMotivation: Bool
    private var isApplyingGeneratedMotivation: Bool = false
    private var hasRequestedInitialMotivation: Bool = false

    init(store: BackroomsSessionStore, existing: BackroomsCaller?) {
        self.store = store
        self.existing = existing
        if let existing {
            self.draft = CallerEditorDraft(
                name: existing.name,
                gender: existing.gender,
                age: existing.age,
                voice: existing.voice,
                motivation: existing.motivation
            )
            self.hasUserEditedMotivation = true
            let trimmed = existing.motivation.trimmingCharacters(in: .whitespacesAndNewlines)
            if !trimmed.isEmpty {
                self.motivationHistory = [trimmed]
            }
        } else {
            self.draft = CallerEditorDraft(
                name: "",
                gender: .male,
                age: .twenties,
                voice: .panicked,
                motivation: ""
            )
            self.hasUserEditedMotivation = false
        }
    }

    var isEditing: Bool { existing != nil }

    var headerTitle: String {
        if let existing {
            return "EDIT CALLER // \(store.levelLabel(for: existing))"
        }
        return "NEW CALLER // \(store.levelLabel(for: store.callers.count))"
    }

    var loadingVoicePreview: VoiceUrgency? {
        store.loadingVoicePreview
    }

    var playingVoicePreview: VoiceUrgency? {
        store.playingVoicePreview
    }

    var canSave: Bool {
        draft.canSave && !isSaving
    }

    func onAppearIfNeeded() {
        guard existing == nil, !hasRequestedInitialMotivation else { return }
        hasRequestedInitialMotivation = true
        if draft.motivation.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            requestMotivationSuggestion(avoidCurrent: false, includeLocalNews: false)
        }
    }

    func onMotivationTextChanged(_ newValue: String) {
        guard !isApplyingGeneratedMotivation else { return }
        let trimmed = newValue.trimmingCharacters(in: .whitespacesAndNewlines)
        hasUserEditedMotivation = !trimmed.isEmpty
        groundedNewsHeadline = nil
        groundedNewsCity = nil
    }

    func selectGender(_ gender: CallerGender) {
        if draft.gender != gender {
            draft.gender = gender
            store.stopVoicePreview()
            refreshAutoSuggestedMotivationIfEligible()
        }
    }

    func selectAge(_ age: CallerAge) {
        if draft.age != age {
            draft.age = age
            store.stopVoicePreview()
            refreshAutoSuggestedMotivationIfEligible()
        }
    }

    func selectVoice(_ voice: VoiceUrgency) {
        let changed = draft.voice != voice
        draft.voice = voice
        if changed {
            refreshAutoSuggestedMotivationIfEligible()
        }
    }

    func generateNewMotivation() {
        hasUserEditedMotivation = false
        requestMotivationSuggestion(avoidCurrent: true, includeLocalNews: true)
    }

    func toggleVoicePreview(_ voice: VoiceUrgency) {
        let changed = draft.voice != voice
        draft.voice = voice
        if changed {
            refreshAutoSuggestedMotivationIfEligible()
        }
        store.toggleVoicePreview(
            voice,
            gender: draft.gender,
            age: draft.age,
            callerName: draft.name,
            motivation: draft.motivation
        )
    }

    func stopVoicePreview() {
        store.stopVoicePreview()
    }

    func cancelPendingTasks() {
        motivationTask?.cancel()
        motivationTask = nil
        isGeneratingMotivation = false
        isScanningLocalNews = false
        store.stopVoicePreview()
    }

    private func refreshAutoSuggestedMotivationIfEligible() {
        guard !hasUserEditedMotivation else { return }
        requestMotivationSuggestion(avoidCurrent: false, includeLocalNews: false)
    }

    private func requestMotivationSuggestion(avoidCurrent: Bool, includeLocalNews: Bool) {
        motivationTask?.cancel()
        if avoidCurrent {
            let current = draft.motivation.trimmingCharacters(in: .whitespacesAndNewlines)
            if !current.isEmpty, !motivationHistory.contains(current) {
                motivationHistory.append(current)
                if motivationHistory.count > 8 {
                    motivationHistory.removeFirst(motivationHistory.count - 8)
                }
            }
        }

        let targetGender = draft.gender
        let targetAge = draft.age
        let targetVoice = draft.voice
        let targetName = draft.name.trimmingCharacters(in: .whitespacesAndNewlines)
        let historySnapshot = avoidCurrent ? motivationHistory : []
        isGeneratingMotivation = true
        isScanningLocalNews = includeLocalNews

        motivationTask = Task { @MainActor [weak self] in
            guard let self else { return }
            let result = await store.suggestMotivation(
                gender: targetGender,
                age: targetAge,
                voice: targetVoice,
                callerName: targetName.isEmpty ? nil : targetName,
                previousMotivations: historySnapshot,
                includeLocalNews: includeLocalNews
            )
            guard !Task.isCancelled else { return }
            // Ignore stale result if the user already started typing manually.
            if !avoidCurrent && hasUserEditedMotivation {
                isGeneratingMotivation = false
                isScanningLocalNews = false
                return
            }
            let suggested = result.motivation
            isApplyingGeneratedMotivation = true
            draft.motivation = suggested
            isApplyingGeneratedMotivation = false
            groundedNewsHeadline = result.usedLocalNews ? result.newsHeadline : nil
            groundedNewsCity = result.usedLocalNews ? result.city : nil
            if !suggested.isEmpty, !motivationHistory.contains(suggested) {
                motivationHistory.append(suggested)
                if motivationHistory.count > 8 {
                    motivationHistory.removeFirst(motivationHistory.count - 8)
                }
            }
            isGeneratingMotivation = false
            isScanningLocalNews = false
        }
    }

    func saveCaller(onDone: () -> Void) async {
        guard draft.canSave else { return }
        motivationTask?.cancel()
        motivationTask = nil
        isGeneratingMotivation = false
        isScanningLocalNews = false
        isSaving = true
        defer { isSaving = false }

        let caller = BackroomsCaller(
            id: existing?.id ?? UUID().uuidString,
            name: draft.name.trimmingCharacters(in: .whitespacesAndNewlines),
            gender: draft.gender,
            age: draft.age,
            voice: draft.voice,
            motivation: draft.motivation.trimmingCharacters(in: .whitespacesAndNewlines)
        )
        await store.saveCaller(caller, isNew: existing == nil)
        store.stopVoicePreview()
        onDone()
    }

    func deleteExistingCaller(onDone: () -> Void) async {
        guard let existing else { return }
        cancelPendingTasks()
        await store.deleteCaller(existing)
        onDone()
    }
}

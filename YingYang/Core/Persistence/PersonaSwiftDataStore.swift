import Foundation
import SwiftData

@MainActor
protocol PersonaPersistenceStoreProtocol: AnyObject, Sendable {
    var modelContainer: ModelContainer { get }
    func seedIfNeeded(legacyCallers: [BackroomsCaller]?) -> [BackroomsCaller]
    func fetchCallers() -> [BackroomsCaller]
    @discardableResult
    func upsertCaller(_ caller: BackroomsCaller, isPendingSync: Bool) -> [BackroomsCaller]
    @discardableResult
    func reconcileSyncedCaller(localID: String, synced: BackroomsCaller) -> [BackroomsCaller]
    @discardableResult
    func deleteCaller(id: String) -> [BackroomsCaller]
    @discardableResult
    func mergeRemoteCallers(_ remoteCallers: [BackroomsCaller]) -> [BackroomsCaller]
}

@MainActor
final class PersonaSwiftDataStore: PersonaPersistenceStoreProtocol {
    let modelContainer: ModelContainer
    private let modelContext: ModelContext
    private let preferences: any UserPreferencesStoreProtocol
    private let logger: LoggerService?

    static func makeModelContainer(inMemory: Bool = false) -> ModelContainer {
        let schema = Schema([StoredPersona.self])
        let configuration = ModelConfiguration(schema: schema, isStoredInMemoryOnly: inMemory)
        do {
            return try ModelContainer(for: schema, configurations: [configuration])
        } catch {
            if !inMemory {
                let fallbackConfig = ModelConfiguration(schema: schema, isStoredInMemoryOnly: true)
                if let fallbackContainer = try? ModelContainer(for: schema, configurations: [fallbackConfig]) {
                    return fallbackContainer
                }
            }
            fatalError("Could not create SwiftData ModelContainer for StoredPersona: \(error)")
        }
    }

    init(
        modelContainer: ModelContainer? = nil,
        preferences: any UserPreferencesStoreProtocol,
        logger: LoggerService? = nil
    ) {
        let resolvedContainer = modelContainer ?? Self.makeModelContainer()
        self.modelContainer = resolvedContainer
        self.modelContext = resolvedContainer.mainContext
        self.preferences = preferences
        self.logger = logger
    }

    func seedIfNeeded(legacyCallers: [BackroomsCaller]?) -> [BackroomsCaller] {
        let existingRecords = fetchStoredRecords()
        if !existingRecords.isEmpty {
            if !preferences.hasSeededSwiftDataPersonas {
                preferences.hasSeededSwiftDataPersonas = true
            }
            return existingRecords.map { $0.toDomain() }
        }

        guard !preferences.hasSeededSwiftDataPersonas else {
            return []
        }

        let defaultByID = Dictionary(
            uniqueKeysWithValues: BackroomsCaller.defaultCallers.map { ($0.id, $0) }
        )

        let seedSource: [BackroomsCaller]
        let migratingFromLegacy: Bool
        if let legacyCallers, !legacyCallers.isEmpty {
            seedSource = legacyCallers
            migratingFromLegacy = true
        } else {
            seedSource = BackroomsCaller.defaultCallers
            migratingFromLegacy = false
        }

        let now = Date()
        for (index, caller) in seedSource.enumerated() {
            let isCustomOrModified = migratingFromLegacy && (defaultByID[caller.id] != caller)
            let record = StoredPersona(
                from: caller,
                sortOrder: index,
                isPendingSync: isCustomOrModified,
                now: now
            )
            modelContext.insert(record)
        }

        saveContext(operation: "seedIfNeeded")
        preferences.hasSeededSwiftDataPersonas = true
        if migratingFromLegacy {
            preferences.clearLegacyLocalCallers()
        }
        return fetchCallers()
    }

    func fetchCallers() -> [BackroomsCaller] {
        fetchStoredRecords().map { $0.toDomain() }
    }

    @discardableResult
    func upsertCaller(_ caller: BackroomsCaller, isPendingSync: Bool) -> [BackroomsCaller] {
        let now = Date()
        if let existing = fetchRecord(id: caller.id) {
            existing.apply(caller, isPendingSync: isPendingSync, now: now)
        } else {
            let nextOrder = (fetchStoredRecords().map(\.sortOrder).max() ?? -1) + 1
            let record = StoredPersona(
                from: caller,
                sortOrder: nextOrder,
                isPendingSync: isPendingSync,
                now: now
            )
            modelContext.insert(record)
        }

        saveContext(operation: "upsertCaller(\(caller.id))")
        return fetchCallers()
    }

    @discardableResult
    func reconcileSyncedCaller(localID: String, synced: BackroomsCaller) -> [BackroomsCaller] {
        let now = Date()
        if localID == synced.id {
            if let existing = fetchRecord(id: synced.id) {
                existing.apply(synced, isPendingSync: false, now: now)
            } else {
                let nextOrder = (fetchStoredRecords().map(\.sortOrder).max() ?? -1) + 1
                modelContext.insert(
                    StoredPersona(from: synced, sortOrder: nextOrder, isPendingSync: false, now: now)
                )
            }
        } else {
            let localRecord = fetchRecord(id: localID)
            let preservedOrder = localRecord?.sortOrder ?? ((fetchStoredRecords().map(\.sortOrder).max() ?? -1) + 1)
            let preservedCreatedAt = localRecord?.createdAt ?? now

            if let localRecord {
                modelContext.delete(localRecord)
            }

            if let existingSynced = fetchRecord(id: synced.id) {
                existingSynced.apply(synced, sortOrder: preservedOrder, isPendingSync: false, now: now)
            } else {
                let replacement = StoredPersona(
                    id: synced.id,
                    name: synced.name,
                    genderRaw: synced.gender.rawValue,
                    ageRaw: synced.age.rawValue,
                    voiceRaw: synced.voice.rawValue,
                    motivation: synced.motivation,
                    sortOrder: preservedOrder,
                    isPendingSync: false,
                    createdAt: preservedCreatedAt,
                    updatedAt: now
                )
                modelContext.insert(replacement)
            }
        }

        saveContext(operation: "reconcileSyncedCaller(\(localID) -> \(synced.id))")
        return fetchCallers()
    }

    @discardableResult
    func deleteCaller(id: String) -> [BackroomsCaller] {
        if let record = fetchRecord(id: id) {
            modelContext.delete(record)
            saveContext(operation: "deleteCaller(\(id))")
            normalizeSortOrders()
        }
        return fetchCallers()
    }

    @discardableResult
    func mergeRemoteCallers(_ remoteCallers: [BackroomsCaller]) -> [BackroomsCaller] {
        let now = Date()
        let existingRecords = fetchStoredRecords()
        let existingByID = Dictionary(uniqueKeysWithValues: existingRecords.map { ($0.id, $0) })
        let remoteIDs = Set(remoteCallers.map(\.id))

        for (index, remote) in remoteCallers.enumerated() {
            if let existing = existingByID[remote.id] {
                if existing.isPendingSync {
                    existing.sortOrder = index
                } else {
                    existing.apply(remote, sortOrder: index, isPendingSync: false, now: now)
                }
            } else {
                let inserted = StoredPersona(
                    from: remote,
                    sortOrder: index,
                    isPendingSync: false,
                    now: now
                )
                modelContext.insert(inserted)
            }
        }

        var nextPendingOrder = remoteCallers.count
        for record in existingRecords where !remoteIDs.contains(record.id) {
            if record.isPendingSync {
                record.sortOrder = nextPendingOrder
                nextPendingOrder += 1
            } else {
                modelContext.delete(record)
            }
        }

        saveContext(operation: "mergeRemoteCallers(count: \(remoteCallers.count))")
        return fetchCallers()
    }

    // MARK: - Private Helpers

    private func fetchStoredRecords() -> [StoredPersona] {
        let descriptor = FetchDescriptor<StoredPersona>(
            sortBy: [
                SortDescriptor(\StoredPersona.sortOrder, order: .forward),
                SortDescriptor(\StoredPersona.createdAt, order: .forward),
            ]
        )
        do {
            return try modelContext.fetch(descriptor)
        } catch {
            logger?.error("SwiftData fetch StoredPersona failed: \(error.localizedDescription)")
            return []
        }
    }

    private func fetchRecord(id: String) -> StoredPersona? {
        let targetID = id
        var descriptor = FetchDescriptor<StoredPersona>(
            predicate: #Predicate<StoredPersona> { $0.id == targetID }
        )
        descriptor.fetchLimit = 1
        do {
            return try modelContext.fetch(descriptor).first
        } catch {
            logger?.error("SwiftData fetch StoredPersona(\(id)) failed: \(error.localizedDescription)")
            return nil
        }
    }

    private func normalizeSortOrders() {
        let records = fetchStoredRecords()
        var didChange = false
        for (index, record) in records.enumerated() where record.sortOrder != index {
            record.sortOrder = index
            didChange = true
        }
        if didChange {
            saveContext(operation: "normalizeSortOrders")
        }
    }

    private func saveContext(operation: String) {
        do {
            if modelContext.hasChanges {
                try modelContext.save()
            }
        } catch {
            logger?.error("SwiftData save failed during \(operation): \(error.localizedDescription)")
        }
    }
}

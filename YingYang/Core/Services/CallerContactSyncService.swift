import Contacts
import Foundation

nonisolated enum CallerContactAuthorizationState: Equatable, Sendable {
    case notDetermined
    case authorized
    case limited
    case denied
    case restricted

    var canWriteManagedContact: Bool {
        switch self {
        case .authorized, .limited:
            true
        case .notDetermined, .denied, .restricted:
            false
        }
    }

    var badgeLabel: String {
        switch self {
        case .authorized:
            "ACTIVE"
        case .limited:
            "LIMITED"
        case .notDetermined:
            "ALLOW ACCESS"
        case .denied:
            "DENIED"
        case .restricted:
            "RESTRICTED"
        }
    }
}

nonisolated enum CallerContactSyncOutcome: Equatable, Sendable {
    case synced(displayName: String, phoneNumber: String)
    case skippedDisabled
    case missingCallerNumber
    case permissionDenied
    case failed(String)
}

nonisolated protocol CallerContactSyncServiceProtocol: Sendable {
    func authorizationState() -> CallerContactAuthorizationState
    func requestAuthorization() async -> CallerContactAuthorizationState
    func syncCallerContact(
        personaName: String,
        phoneNumber: String,
        requestPermissionIfNeeded: Bool
    ) async -> CallerContactSyncOutcome
    func removeManagedContact() async -> Bool
    var hasManagedContact: Bool { get }
    var lastSyncedName: String? { get }
}

nonisolated final class CallerContactSyncService: CallerContactSyncServiceProtocol, @unchecked Sendable {
    private let contactStore = CNContactStore()
    private let preferences: any UserPreferencesStoreProtocol
    private let logger: LoggerService

    init(
        preferences: any UserPreferencesStoreProtocol,
        logger: LoggerService
    ) {
        self.preferences = preferences
        self.logger = logger
    }

    var hasManagedContact: Bool {
        guard let identifier = preferences.callerContactIdentifier else {
            return false
        }
        return !identifier.isEmpty
    }

    var lastSyncedName: String? {
        preferences.lastSyncedCallerName
    }

    func authorizationState() -> CallerContactAuthorizationState {
        Self.mapStatus(CNContactStore.authorizationStatus(for: .contacts))
    }

    func requestAuthorization() async -> CallerContactAuthorizationState {
        let current = authorizationState()
        guard current == .notDetermined else {
            return current
        }
        let store = contactStore
        let logger = logger
        let granted: Bool = await Task.detached(priority: .userInitiated) {
            do {
                return try await store.requestAccess(for: .contacts)
            } catch {
                logger.warning("Contacts permission request failed: \(error.localizedDescription)")
                return false
            }
        }.value
        let updated = authorizationState()
        logger.info("Contacts authorization resolved (granted=\(granted), state=\(updated.badgeLabel))")
        return updated
    }

    func syncCallerContact(
        personaName: String,
        phoneNumber: String,
        requestPermissionIfNeeded: Bool
    ) async -> CallerContactSyncOutcome {
        let trimmedName = personaName.trimmingCharacters(in: .whitespacesAndNewlines)
        let displayName = trimmedName.isEmpty ? "Incoming Call" : trimmedName
        let normalizedPhone = Self.normalizePhoneNumber(phoneNumber)
        guard !normalizedPhone.isEmpty else {
            return .missingCallerNumber
        }

        var status = authorizationState()
        if status == .notDetermined && requestPermissionIfNeeded {
            status = await requestAuthorization()
        }
        guard status.canWriteManagedContact else {
            return .permissionDenied
        }

        let store = contactStore
        let savedIdentifier = preferences.callerContactIdentifier
        let logger = logger

        let result: Result<String, Error> = await Task.detached(priority: .userInitiated) {
            do {
                let identifier = try Self.upsertContact(
                    in: store,
                    savedIdentifier: savedIdentifier,
                    displayName: displayName,
                    phoneNumber: normalizedPhone
                )
                return .success(identifier)
            } catch {
                logger.warning("Failed to sync caller contact '\(displayName)': \(error.localizedDescription)")
                return .failure(error)
            }
        }.value

        switch result {
        case .success(let identifier):
            preferences.callerContactIdentifier = identifier
            preferences.lastSyncedCallerName = displayName
            preferences.callerLinePhoneNumber = normalizedPhone
            logger.info("Synced caller ID contact '\(displayName)' for line \(normalizedPhone)")
            return .synced(displayName: displayName, phoneNumber: normalizedPhone)
        case .failure(let error):
            return .failed(error.localizedDescription)
        }
    }

    func removeManagedContact() async -> Bool {
        guard let savedIdentifier = preferences.callerContactIdentifier, !savedIdentifier.isEmpty else {
            preferences.lastSyncedCallerName = nil
            return true
        }

        let status = authorizationState()
        guard status.canWriteManagedContact else {
            return false
        }

        let store = contactStore
        let logger = logger
        let removed: Bool = await Task.detached(priority: .userInitiated) {
            let keys: [CNKeyDescriptor] = [CNContactIdentifierKey as CNKeyDescriptor]
            do {
                let contact = try store.unifiedContact(withIdentifier: savedIdentifier, keysToFetch: keys)
                guard let mutable = contact.mutableCopy() as? CNMutableContact else {
                    return false
                }
                let saveRequest = CNSaveRequest()
                saveRequest.delete(mutable)
                try store.execute(saveRequest)
                return true
            } catch let error as CNError where error.code == .recordDoesNotExist {
                return true
            } catch {
                logger.warning("Failed to delete managed caller contact: \(error.localizedDescription)")
                return false
            }
        }.value

        if removed {
            preferences.callerContactIdentifier = nil
            preferences.lastSyncedCallerName = nil
            logger.info("Removed managed caller ID contact")
        }
        return removed
    }

    // MARK: - Private Helpers

    private static func mapStatus(_ status: CNAuthorizationStatus) -> CallerContactAuthorizationState {
        switch status {
        case .notDetermined:
            return .notDetermined
        case .authorized:
            return .authorized
        case .limited:
            return .limited
        case .denied:
            return .denied
        case .restricted:
            return .restricted
        @unknown default:
            return .denied
        }
    }

    private static func normalizePhoneNumber(_ raw: String) -> String {
        let trimmed = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return "" }
        let digits = trimmed.filter(\.isNumber)
        guard digits.count >= 5 else { return "" }
        return "+\(digits)"
    }

    private static func upsertContact(
        in store: CNContactStore,
        savedIdentifier: String?,
        displayName: String,
        phoneNumber: String
    ) throws -> String {
        // Never request CNContactNoteKey — reading/writing notes requires a special Apple entitlement.
        let keysToFetch: [CNKeyDescriptor] = [
            CNContactIdentifierKey as CNKeyDescriptor,
            CNContactNamePrefixKey as CNKeyDescriptor,
            CNContactGivenNameKey as CNKeyDescriptor,
            CNContactMiddleNameKey as CNKeyDescriptor,
            CNContactFamilyNameKey as CNKeyDescriptor,
            CNContactNameSuffixKey as CNKeyDescriptor,
            CNContactNicknameKey as CNKeyDescriptor,
            CNContactOrganizationNameKey as CNKeyDescriptor,
            CNContactPhoneNumbersKey as CNKeyDescriptor,
        ]

        var existingContact: CNContact?
        if let savedIdentifier, !savedIdentifier.isEmpty {
            existingContact = try? store.unifiedContact(
                withIdentifier: savedIdentifier,
                keysToFetch: keysToFetch
            )
        }

        if existingContact == nil {
            let predicate = CNContact.predicateForContacts(matching: CNPhoneNumber(stringValue: phoneNumber))
            let matches = (try? store.unifiedContacts(matching: predicate, keysToFetch: keysToFetch)) ?? []
            // Only adopt an existing contact if it exclusively represents this single line number,
            // avoiding accidentally renaming a user's multi-number personal contact card.
            existingContact = matches.first(where: { $0.phoneNumbers.count <= 1 })
        }

        let labeledPhone = CNLabeledValue(
            label: CNLabelPhoneNumberMobile,
            value: CNPhoneNumber(stringValue: phoneNumber)
        )

        if let existingContact, let mutable = existingContact.mutableCopy() as? CNMutableContact {
            applyCallerIdentity(displayName: displayName, phoneNumber: labeledPhone, to: mutable)
            let saveRequest = CNSaveRequest()
            saveRequest.update(mutable)
            try store.execute(saveRequest)
            return existingContact.identifier
        }

        let created = CNMutableContact()
        applyCallerIdentity(displayName: displayName, phoneNumber: labeledPhone, to: created)
        let saveRequest = CNSaveRequest()
        saveRequest.add(created, toContainerWithIdentifier: nil)
        try store.execute(saveRequest)

        if !created.identifier.isEmpty {
            return created.identifier
        }
        let predicate = CNContact.predicateForContacts(matching: CNPhoneNumber(stringValue: phoneNumber))
        let refetched = try? store.unifiedContacts(
            matching: predicate,
            keysToFetch: [CNContactIdentifierKey as CNKeyDescriptor, CNContactGivenNameKey as CNKeyDescriptor]
        )
        return refetched?.first(where: { $0.givenName == displayName })?.identifier ?? created.identifier
    }

    private static func applyCallerIdentity(
        displayName: String,
        phoneNumber: CNLabeledValue<CNPhoneNumber>,
        to contact: CNMutableContact
    ) {
        // Place the full persona name in givenName and clear all other name fields so iOS
        // renders the exact persona name cleanly regardless of First/Last display order settings.
        contact.namePrefix = ""
        contact.givenName = displayName
        contact.middleName = ""
        contact.familyName = ""
        contact.nameSuffix = ""
        contact.nickname = ""
        contact.organizationName = ""
        contact.phoneNumbers = [phoneNumber]
    }
}

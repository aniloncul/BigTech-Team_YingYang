import Foundation
import Security

nonisolated protocol KeychainStoreProtocol: Sendable {
    func saveAccessToken(_ token: String)
    func saveRefreshToken(_ token: String)
    func readAccessToken() -> String?
    func readRefreshToken() -> String?
    func clearTokens()
}

nonisolated final class KeychainStore: KeychainStoreProtocol, @unchecked Sendable {
    private let service = "com.lifeline.yingyang.auth"
    private let accessTokenAccount = "access_token"
    private let refreshTokenAccount = "refresh_token"
    private let lock = NSLock()

    func saveAccessToken(_ token: String) {
        save(value: token, account: accessTokenAccount)
    }

    func saveRefreshToken(_ token: String) {
        save(value: token, account: refreshTokenAccount)
    }

    func readAccessToken() -> String? {
        read(account: accessTokenAccount)
    }

    func readRefreshToken() -> String? {
        read(account: refreshTokenAccount)
    }

    func clearTokens() {
        delete(account: accessTokenAccount)
        delete(account: refreshTokenAccount)
    }

    private func save(value: String, account: String) {
        lock.lock()
        defer { lock.unlock() }

        let data = Data(value.utf8)
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account
        ]

        SecItemDelete(query as CFDictionary)

        var insertQuery = query
        insertQuery[kSecValueData as String] = data
        insertQuery[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
        SecItemAdd(insertQuery as CFDictionary, nil)
    }

    private func read(account: String) -> String? {
        lock.lock()
        defer { lock.unlock() }

        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account,
            kSecReturnData as String: true,
            kSecMatchLimit as String: kSecMatchLimitOne
        ]

        var result: AnyObject?
        let status = SecItemCopyMatching(query as CFDictionary, &result)
        guard status == errSecSuccess, let data = result as? Data else {
            return nil
        }
        return String(data: data, encoding: .utf8)
    }

    private func delete(account: String) {
        lock.lock()
        defer { lock.unlock() }

        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account
        ]
        SecItemDelete(query as CFDictionary)
    }
}

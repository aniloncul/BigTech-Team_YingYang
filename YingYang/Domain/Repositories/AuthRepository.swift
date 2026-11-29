import Foundation

nonisolated protocol AuthRepository: Sendable {
    func authenticateWithGoogle(
        idToken: String?,
        authorizationCode: String?,
        codeVerifier: String?,
        redirectURI: String?
    ) async throws -> AuthSession

    func authenticateDeveloperDemo(email: String?, name: String?) async throws -> AuthSession
    func refreshSession() async throws -> AuthSession
    func currentUser() async throws -> User?
    func logout() async
    func deleteAccount() async throws
}

import Foundation

nonisolated struct AuthenticateWithGoogleUseCase: Sendable {
    private let repository: any AuthRepository

    init(repository: any AuthRepository) {
        self.repository = repository
    }

    func executeGooglePKCE(
        idToken: String?,
        authorizationCode: String?,
        codeVerifier: String?,
        redirectURI: String?
    ) async throws -> AuthSession {
        try await repository.authenticateWithGoogle(
            idToken: idToken,
            authorizationCode: authorizationCode,
            codeVerifier: codeVerifier,
            redirectURI: redirectURI
        )
    }

    func executeDeveloperDemo(email: String? = nil, name: String? = nil) async throws -> AuthSession {
        try await repository.authenticateDeveloperDemo(email: email, name: name)
    }
}

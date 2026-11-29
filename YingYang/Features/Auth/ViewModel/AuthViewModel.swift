import Foundation
import Observation

@Observable
final class AuthViewModel {
    let display = AuthDisplayModel()
    var backendMode: BackendMode
    var liveBaseURLString: String
    var isLoading: Bool = false
    var errorMessage: String?

    private let authUseCase: AuthenticateWithGoogleUseCase
    private let googleAuthService: any GoogleAuthServiceProtocol
    private let environment: () -> AppEnvironment
    private let onUpdateBackendEnvironment: (BackendMode, String) async -> Void
    private let haptics: any HapticsServiceProtocol

    init(
        authUseCase: AuthenticateWithGoogleUseCase,
        googleAuthService: any GoogleAuthServiceProtocol,
        environment: @escaping () -> AppEnvironment,
        onUpdateBackendEnvironment: @escaping (BackendMode, String) async -> Void,
        haptics: any HapticsServiceProtocol
    ) {
        self.authUseCase = authUseCase
        self.googleAuthService = googleAuthService
        self.environment = environment
        self.onUpdateBackendEnvironment = onUpdateBackendEnvironment
        self.haptics = haptics
        let current = environment()
        self.backendMode = current.mode
        self.liveBaseURLString = current.liveBaseURLString
    }

    var currentBackendMode: BackendMode {
        backendMode
    }

    func setBackendMode(_ mode: BackendMode) async {
        backendMode = mode
        errorMessage = nil
        await onUpdateBackendEnvironment(mode, liveBaseURLString)
        haptics.impactLight()
    }

    func applyLiveBaseURL() async {
        errorMessage = nil
        let trimmed = liveBaseURLString.trimmingCharacters(in: .whitespacesAndNewlines)
        let normalized = trimmed.isEmpty ? "http://127.0.0.1:8000" : trimmed
        liveBaseURLString = normalized
        await onUpdateBackendEnvironment(backendMode, normalized)
        haptics.impactLight()
    }

    func signInWithGoogle(onAuthenticated: (User) -> Void) async {
        isLoading = true
        errorMessage = nil
        defer { isLoading = false }

        do {
            let env = environment()
            let session: AuthSession
            if env.mode == .simulated {
                session = try await authUseCase.executeGooglePKCE(
                    idToken: nil,
                    authorizationCode: "sim_pkce_code",
                    codeVerifier: "sim_verifier",
                    redirectURI: env.googleRedirectURI
                )
            } else {
                let pkce = try await googleAuthService.signInWithPKCE(
                    clientID: env.googleClientID,
                    redirectURI: env.googleRedirectURI
                )
                session = try await authUseCase.executeGooglePKCE(
                    idToken: nil,
                    authorizationCode: pkce.authorizationCode,
                    codeVerifier: pkce.codeVerifier,
                    redirectURI: pkce.redirectURI
                )
            }
            haptics.notifySuccess()
            onAuthenticated(session.user)
        } catch let error as AppError {
            if case .cancelled = error {
                return
            }
            haptics.notifyError()
            errorMessage = error.localizedDescription
        } catch {
            haptics.notifyError()
            errorMessage = error.localizedDescription
        }
    }

    #if DEBUG
    func signInDeveloperDemo(onAuthenticated: (User) -> Void) async {
        isLoading = true
        errorMessage = nil
        defer { isLoading = false }

        do {
            let demo = googleAuthService.signInDeveloperDemo()
            let session = try await authUseCase.executeDeveloperDemo(
                email: demo.email,
                name: demo.name
            )
            haptics.notifySuccess()
            onAuthenticated(session.user)
        } catch {
            haptics.notifyError()
            errorMessage = error.localizedDescription
        }
    }
    #endif
}

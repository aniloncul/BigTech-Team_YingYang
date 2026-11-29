import AuthenticationServices
import CryptoKit
import Foundation
import UIKit

nonisolated struct GooglePKCEAuthResult: Sendable {
    let authorizationCode: String
    let codeVerifier: String
    let redirectURI: String
}

@MainActor
protocol GoogleAuthServiceProtocol {
    func signInWithPKCE(clientID: String, redirectURI: String) async throws -> GooglePKCEAuthResult
    #if DEBUG
    func signInDeveloperDemo() -> (email: String, name: String)
    #endif
}

@MainActor
final class GoogleAuthService: NSObject, GoogleAuthServiceProtocol {
    private var activeSession: ASWebAuthenticationSession?

    func signInWithPKCE(clientID: String, redirectURI: String) async throws -> GooglePKCEAuthResult {
        let codeVerifier = Self.generateCodeVerifier()
        let codeChallenge = Self.generateCodeChallenge(from: codeVerifier)

        guard let callbackScheme = URL(string: redirectURI)?.scheme else {
            throw AppError.validation("Invalid Google OAuth redirect URI.")
        }

        var components = URLComponents(string: "https://accounts.google.com/o/oauth2/v2/auth")!
        components.queryItems = [
            URLQueryItem(name: "client_id", value: clientID),
            URLQueryItem(name: "redirect_uri", value: redirectURI),
            URLQueryItem(name: "response_type", value: "code"),
            URLQueryItem(name: "scope", value: "openid email profile"),
            URLQueryItem(name: "code_challenge", value: codeChallenge),
            URLQueryItem(name: "code_challenge_method", value: "S256"),
            URLQueryItem(name: "prompt", value: "select_account")
        ]

        guard let authURL = components.url else {
            throw AppError.validation("Unable to build Google authorization URL.")
        }

        return try await withCheckedThrowingContinuation { continuation in
            let session = ASWebAuthenticationSession(
                url: authURL,
                callbackURLScheme: callbackScheme
            ) { [weak self] callbackURL, error in
                Task { @MainActor in
                    self?.activeSession = nil
                }

                if let authError = error as? ASWebAuthenticationSessionError,
                   authError.code == .canceledLogin {
                    continuation.resume(throwing: AppError.cancelled)
                    return
                }
                if let error {
                    continuation.resume(throwing: AppError.network(error.localizedDescription))
                    return
                }
                guard let callbackURL,
                      let items = URLComponents(url: callbackURL, resolvingAgainstBaseURL: false)?.queryItems,
                      let code = items.first(where: { $0.name == "code" })?.value else {
                    continuation.resume(throwing: AppError.unauthorized)
                    return
                }

                continuation.resume(returning: GooglePKCEAuthResult(
                    authorizationCode: code,
                    codeVerifier: codeVerifier,
                    redirectURI: redirectURI
                ))
            }

            session.presentationContextProvider = self
            session.prefersEphemeralWebBrowserSession = true
            self.activeSession = session
            session.start()
        }
    }

    #if DEBUG
    func signInDeveloperDemo() -> (email: String, name: String) {
        ("alex.mueller@lifeline-dev.de", "Alex Mueller")
    }
    #endif

    private static func generateCodeVerifier() -> String {
        var bytes = [UInt8](repeating: 0, count: 32)
        _ = SecRandomCopyBytes(kSecRandomDefault, bytes.count, &bytes)
        return Data(bytes).base64URLEncodedString()
    }

    private static func generateCodeChallenge(from verifier: String) -> String {
        let digest = SHA256.hash(data: Data(verifier.utf8))
        return Data(digest).base64URLEncodedString()
    }
}

extension GoogleAuthService: ASWebAuthenticationPresentationContextProviding {
    func presentationAnchor(for session: ASWebAuthenticationSession) -> ASPresentationAnchor {
        let scenes = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
        if let keyWindow = scenes.flatMap(\.windows).first(where: \.isKeyWindow) {
            return keyWindow
        }
        return ASPresentationAnchor(windowScene: scenes[0])
    }
}

private extension Data {
    nonisolated func base64URLEncodedString() -> String {
        base64EncodedString()
            .replacingOccurrences(of: "+", with: "-")
            .replacingOccurrences(of: "/", with: "_")
            .replacingOccurrences(of: "=", with: "")
    }
}

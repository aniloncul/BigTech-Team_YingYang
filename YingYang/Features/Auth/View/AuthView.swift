import SwiftUI

struct AuthView: View {
    @Environment(\.theme) private var theme
    @State var viewModel: AuthViewModel
    let onAuthenticated: (User) -> Void

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: theme.spacing.lg) {
                AuthProviderCard(backendMode: viewModel.currentBackendMode)

                if let errorMessage = viewModel.errorMessage {
                    ErrorBanner(message: errorMessage)
                }

                VStack(spacing: theme.spacing.sm) {
                    DSButton(
                        title: "Continue with Google",
                        icon: .shield,
                        emphasis: .primary,
                        size: .hero,
                        isLoading: viewModel.isLoading
                    ) {
                        Task {
                            await viewModel.signInWithGoogle(onAuthenticated: onAuthenticated)
                        }
                    }

                    #if DEBUG
                    DSButton(
                        title: "Instant Developer Sign-In",
                        icon: .sparkle,
                        emphasis: .outline,
                        size: .regular,
                        isDisabled: viewModel.isLoading
                    ) {
                        Task {
                            await viewModel.signInDeveloperDemo(onAuthenticated: onAuthenticated)
                        }
                    }
                    #endif
                }

                DSBanner(
                    title: viewModel.display.regionTag,
                    message: "Uses OAuth 2.0 PKCE via ASWebAuthenticationSession. No paid Apple Developer entitlements required.",
                    icon: .language,
                    tone: .neutral
                )

                BackendModeCard(
                    selectedMode: viewModel.backendMode,
                    baseURLString: $viewModel.liveBaseURLString,
                    onSelectMode: { mode in
                        Task { await viewModel.setBackendMode(mode) }
                    },
                    onApplyURL: {
                        Task { await viewModel.applyLiveBaseURL() }
                    }
                )
            }
            .padding(theme.spacing.md)
        }
        .background(theme.colors.bgPrimary.ignoresSafeArea())
        .navigationTitle("Account Sign-In")
        .navigationBarTitleDisplayMode(.inline)
    }
}

import SwiftUI

struct PhoneVerificationView: View {
    @Environment(\.theme) private var theme
    @State var viewModel: PhoneVerificationViewModel
    let onVerified: (User) -> Void
    let onRequireReauth: () -> Void

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: theme.spacing.lg) {
                switch viewModel.step {
                case .enterNumber:
                    VerificationStepHeader(
                        title: "Verify your German mobile number",
                        subtitle: viewModel.isLiveMode
                            ? "Lifeline sends a real 6-digit SMS via Vonage Verify v2 to your +49 mobile number."
                            : "Simulated mode is active — no real SMS will be sent. Switch to Live Backend below for Vonage SMS.",
                        badgeText: viewModel.isLiveMode ? "Live · Vonage (+49)" : "Simulated · Offline"
                    )

                    DSTextField(
                        label: "German Mobile Number",
                        placeholder: "176 12345678",
                        text: $viewModel.nationalNumberInput,
                        prefix: "+49",
                        keyboardType: .phonePad,
                        helperText: "Enter a German mobile number (15x, 16x, or 17x). Leading 0 is normalized automatically.",
                        errorText: nil
                    )

                    if let errorMessage = viewModel.errorMessage {
                        ErrorBanner(message: errorMessage)
                    }

                    DSButton(
                        title: "Send 6-Digit SMS Code",
                        icon: .phone,
                        emphasis: .primary,
                        size: .hero,
                        isLoading: viewModel.isLoading
                    ) {
                        Task {
                            await viewModel.sendCode()
                        }
                    }

                case .enterCode(_, let formattedE164):
                    VerificationStepHeader(
                        title: "Enter verification code",
                        subtitle: viewModel.isLiveMode
                            ? "We sent a 6-digit SMS code to \(formattedE164) via Vonage Verify v2."
                            : "Simulated verification started for \(formattedE164). No real SMS is sent in Simulated mode.",
                        badgeText: viewModel.isLiveMode ? "Live · Vonage OTP" : "Simulated OTP"
                    )

                    DSTextField(
                        label: "6-Digit SMS Code",
                        placeholder: "123456",
                        text: $viewModel.otpCodeInput,
                        keyboardType: .numberPad,
                        helperText: viewModel.isLiveMode
                            ? "Enter the 6-digit SMS code delivered to your phone."
                            : "Simulated mode accepts any 6 digits (e.g. 123456)."
                    )

                    if let errorMessage = viewModel.errorMessage {
                        ErrorBanner(message: errorMessage)
                    }

                    VStack(spacing: theme.spacing.sm) {
                        DSButton(
                            title: "Verify & Continue",
                            icon: .check,
                            emphasis: .primary,
                            size: .hero,
                            isLoading: viewModel.isLoading
                        ) {
                            Task {
                                await viewModel.verifyCode(onVerified: onVerified)
                            }
                        }

                        HStack(spacing: theme.spacing.sm) {
                            DSButton(
                                title: viewModel.canResend
                                    ? "Resend Code"
                                    : "Resend in \(viewModel.resendRemainingSeconds)s",
                                emphasis: .outline,
                                isDisabled: !viewModel.canResend
                            ) {
                                Task {
                                    await viewModel.sendCode()
                                }
                            }

                            DSButton(title: "Change Number", emphasis: .ghost) {
                                viewModel.changeNumber()
                            }
                        }
                    }
                }

                BackendModeCard(
                    selectedMode: viewModel.backendMode,
                    baseURLString: $viewModel.liveBaseURLString,
                    onSelectMode: { mode in
                        Task {
                            await viewModel.setBackendMode(mode, onRequireReauth: onRequireReauth)
                        }
                    },
                    onApplyURL: {
                        Task { await viewModel.applyLiveBaseURL() }
                    }
                )
            }
            .padding(theme.spacing.md)
        }
        .background(theme.colors.bgPrimary.ignoresSafeArea())
        .navigationTitle("Phone Verification")
        .navigationBarTitleDisplayMode(.inline)
    }
}

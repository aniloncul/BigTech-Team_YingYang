import SwiftUI

struct PhoneSetupView: View {
    @State var viewModel: PhoneSetupViewModel
    let onCompleted: () -> Void

    var body: some View {
        ZStack {
            BackroomsBackground()

            VStack(spacing: 0) {
                FootageHUDBar()

                ScrollView {
                    VStack(alignment: .leading, spacing: BackroomsMetrics.space22) {
                        PhoneSetupBrandHeader()

                        HUDPromptStrip(
                            leftText: viewModel.display.hudLeftText,
                            rightText: viewModel.display.hudRightText,
                            rightColor: BackroomsColor.textMuted
                        )

                        VStack(alignment: .leading, spacing: BackroomsMetrics.spaceSM) {
                            Text(viewModel.display.title)
                                .font(BackroomsFont.headingLG)
                                .tracking(BackroomsMetrics.trackingHeading)
                                .foregroundStyle(BackroomsColor.textPrimary)

                            Text(viewModel.display.body)
                                .font(BackroomsFont.body)
                                .foregroundStyle(BackroomsColor.textSecondary)
                                .lineSpacing(BackroomsMetrics.spaceXS)
                        }

                        VStack(alignment: .leading, spacing: BackroomsMetrics.spaceSM) {
                            Text(viewModel.display.fieldLabel)
                                .font(BackroomsFont.microTag)
                                .tracking(BackroomsMetrics.trackingMicro)
                                .foregroundStyle(BackroomsColor.textAccent)

                            BackroomsPhoneInputRow(
                                countryCode: $viewModel.countryCode,
                                phoneNumber: $viewModel.phoneNumber
                            )

                            Text(viewModel.display.helperText)
                                .font(BackroomsFont.body)
                                .foregroundStyle(BackroomsColor.textMuted)
                        }

                        if let notice = viewModel.statusNotice {
                            BackroomsAlertStrip(message: notice, tone: .accent)
                        }
                    }
                    .padding(.horizontal, BackroomsMetrics.spaceXL)
                    .padding(.top, BackroomsMetrics.space28)
                    .padding(.bottom, BackroomsMetrics.spaceXL)
                }
                .scrollDismissesKeyboard(.interactively)

                VStack(spacing: BackroomsMetrics.spaceSM) {
                    Button(viewModel.isSubmitting ? "[ ARMING LINE... ]" : viewModel.display.ctaTitle) {
                        Task {
                            await viewModel.continueSetup(onCompleted: onCompleted)
                        }
                    }
                    .buttonStyle(BackroomsPrimaryButtonStyle())
                    .disabled(!viewModel.isPhoneValid || viewModel.isSubmitting)

                    if !viewModel.isPhoneValid {
                        Text(viewModel.display.disabledHint)
                            .font(BackroomsFont.microTag)
                            .tracking(BackroomsMetrics.trackingMicro)
                            .foregroundStyle(BackroomsColor.textMuted)
                    }
                }
                .padding(.horizontal, BackroomsMetrics.spaceXL)
                .padding(.bottom, BackroomsMetrics.space20)
            }
        }
        .toolbar(.hidden, for: .navigationBar)
    }
}

import SwiftUI

struct SettingsView: View {
    @State var viewModel: SettingsViewModel
    @Environment(\.dismiss) private var dismiss
    @Environment(\.openURL) private var openURL
    @Environment(\.scenePhase) private var scenePhase

    private var callerIDBadgeColor: Color {
        guard viewModel.isCallerIDSyncEnabled else {
            return BackroomsColor.textMuted
        }
        switch viewModel.callerIDAuthState {
        case .authorized, .limited:
            return BackroomsColor.textExit
        case .notDetermined:
            return BackroomsColor.textAccent
        case .denied, .restricted:
            return BackroomsColor.textRec
        }
    }

    var body: some View {
        ZStack {
            BackroomsBackground()

            VStack(spacing: 0) {
                FootageHUDBar()

                // Custom Found-Footage Nav Bar
                HStack {
                    BackroomsSquareIconButton(
                        systemImage: AppIcon.chevronLeft.systemName,
                        accessibilityLabelText: "Back"
                    ) {
                        dismiss()
                    }
                    Spacer()
                    Text("SETTINGS")
                        .font(BackroomsFont.headingMD)
                        .foregroundStyle(BackroomsColor.textPrimary)
                        .phosphorGlow()
                    Spacer()
                    BackroomsColor.transparent
                        .frame(width: BackroomsMetrics.iconButtonSize, height: BackroomsMetrics.iconButtonSize)
                }
                .padding(.horizontal, BackroomsMetrics.space20)
                .padding(.vertical, BackroomsMetrics.spaceSM)

                ScrollView {
                    VStack(alignment: .leading, spacing: BackroomsMetrics.space20) {
                        HUDPromptStrip(
                            leftText: "UPDATE TARGET LINE",
                            rightText: "ACTIVE",
                            rightColor: BackroomsColor.textExit
                        )

                        VStack(alignment: .leading, spacing: BackroomsMetrics.spaceSM) {
                            Text("TARGET PHONE NUMBER")
                                .font(BackroomsFont.microTag)
                                .tracking(BackroomsMetrics.trackingMicro)
                                .foregroundStyle(BackroomsColor.textAccent)

                            BackroomsPhoneInputRow(
                                countryCode: $viewModel.draft.countryCode,
                                phoneNumber: $viewModel.draft.phoneNumber
                            )

                            Text("All scheduled AI calls will ring this number. Change anytime.")
                                .font(BackroomsFont.body)
                                .foregroundStyle(BackroomsColor.textSecondary)
                        }

                        Button(viewModel.isSavingNumber ? "[ SAVING... ]" : "[ SAVE NUMBER ]") {
                            Task {
                                await viewModel.savePhoneNumber {
                                    dismiss()
                                }
                            }
                        }
                        .buttonStyle(BackroomsPrimaryButtonStyle())
                        .disabled(!viewModel.canSaveNumber)

                        // Caller ID Contact Sync Section
                        HUDPromptStrip(
                            leftText: "CALLER ID DISPLAY",
                            rightText: viewModel.callerIDBadgeLabel,
                            rightColor: callerIDBadgeColor
                        )

                        BackroomsSurfaceCard(highlighted: viewModel.isCallerIDSyncEnabled) {
                            Text("SHOW PERSONA NAME ON CALL SCREEN")
                                .font(BackroomsFont.microTag)
                                .tracking(BackroomsMetrics.trackingMicro)
                                .foregroundStyle(BackroomsColor.textAccent)

                            Text("Updates a single contact for the incoming call line before ringing so your iPhone displays the selected persona's name.")
                                .font(BackroomsFont.body)
                                .foregroundStyle(BackroomsColor.textSecondary)

                            HStack(spacing: BackroomsMetrics.space10) {
                                BackroomsChip(
                                    label: "ON",
                                    isSelected: viewModel.isCallerIDSyncEnabled
                                ) {
                                    Task {
                                        await viewModel.setCallerIDSyncEnabled(true)
                                    }
                                }
                                .disabled(viewModel.isUpdatingCallerID)

                                BackroomsChip(
                                    label: "OFF",
                                    isSelected: !viewModel.isCallerIDSyncEnabled
                                ) {
                                    Task {
                                        await viewModel.setCallerIDSyncEnabled(false)
                                    }
                                }
                                .disabled(viewModel.isUpdatingCallerID)
                            }

                            VStack(alignment: .leading, spacing: BackroomsMetrics.spaceXS) {
                                HStack {
                                    Text("INCOMING LINE")
                                        .font(BackroomsFont.microTag)
                                        .tracking(BackroomsMetrics.trackingMicro)
                                        .foregroundStyle(BackroomsColor.textMuted)
                                    Spacer()
                                    Text(viewModel.callerLineDisplay)
                                        .font(BackroomsFont.bodyMedium)
                                        .foregroundStyle(BackroomsColor.textPrimary)
                                }

                                HStack {
                                    Text("SAVED CONTACT")
                                        .font(BackroomsFont.microTag)
                                        .tracking(BackroomsMetrics.trackingMicro)
                                        .foregroundStyle(BackroomsColor.textMuted)
                                    Spacer()
                                    Text(viewModel.savedContactDisplay)
                                        .font(BackroomsFont.bodyMedium)
                                        .foregroundStyle(
                                            viewModel.hasManagedCallerContact
                                                ? BackroomsColor.textExit
                                                : BackroomsColor.textSecondary
                                        )
                                }
                            }
                            .padding(BackroomsMetrics.spaceMD)
                            .background(BackroomsColor.bgCanvas)
                            .overlay(
                                Rectangle()
                                    .stroke(BackroomsColor.borderDefault, lineWidth: BackroomsMetrics.strokeThin)
                            )

                            if viewModel.isCallerIDSyncEnabled && viewModel.callerIDAuthState == .notDetermined {
                                Button(viewModel.isUpdatingCallerID ? "[ REQUESTING... ]" : "[ ALLOW CONTACTS ACCESS ]") {
                                    Task {
                                        await viewModel.requestContactsPermission()
                                    }
                                }
                                .buttonStyle(BackroomsSecondaryButtonStyle())
                                .disabled(viewModel.isUpdatingCallerID)
                            } else if viewModel.isCallerIDSyncEnabled &&
                                (viewModel.callerIDAuthState == .denied || viewModel.callerIDAuthState == .restricted),
                                let settingsURL = viewModel.systemSettingsURL {
                                Button("[ OPEN iOS SETTINGS ]") {
                                    openURL(settingsURL)
                                }
                                .buttonStyle(BackroomsSecondaryButtonStyle())
                            }

                            if viewModel.hasManagedCallerContact {
                                Button(viewModel.isUpdatingCallerID ? "[ REMOVING... ]" : "[ REMOVE SAVED CONTACT ]") {
                                    Task {
                                        await viewModel.removeManagedCallerContact()
                                    }
                                }
                                .buttonStyle(BackroomsSecondaryButtonStyle())
                                .disabled(viewModel.isUpdatingCallerID)
                            }

                            if let feedback = viewModel.callerIDFeedbackMessage {
                                BackroomsAlertStrip(
                                    message: feedback,
                                    tone: viewModel.callerIDFeedbackIsSuccess ? .exit : .accent
                                )
                            }
                        }

                        // Backend Server URL & Mode Section
                        BackendModeCard(
                            selectedMode: viewModel.backendMode,
                            baseURLString: $viewModel.backendBaseURLString,
                            isApplying: viewModel.isUpdatingBackend,
                            statusMessage: viewModel.backendStatusMessage,
                            statusTone: viewModel.backendStatusTone,
                            showLoopbackWarning: viewModel.showsDeviceLoopbackWarning,
                            onSelectMode: { mode in
                                Task {
                                    await viewModel.selectBackendMode(mode)
                                }
                            },
                            onApplyURL: {
                                Task {
                                    await viewModel.applyBackendURL()
                                }
                            }
                        )
                    }
                    .padding(.horizontal, BackroomsMetrics.spaceXL)
                    .padding(.top, BackroomsMetrics.space20)
                    .padding(.bottom, BackroomsMetrics.spaceXL)
                }
                .scrollDismissesKeyboard(.interactively)
            }
        }
        .toolbar(.hidden, for: .navigationBar)
        .onAppear {
            viewModel.reloadDraft()
            Task {
                await viewModel.refreshCallerIDState()
            }
        }
        .onChange(of: scenePhase) { _, newPhase in
            if newPhase == .active {
                viewModel.reloadDraft()
            }
        }
    }
}

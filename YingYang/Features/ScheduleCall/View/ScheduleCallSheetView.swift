import SwiftUI

struct ScheduleCallSheetView: View {
    @State var viewModel: ScheduleCallViewModel
    @Environment(\.dismiss) private var dismiss
    @Environment(\.openURL) private var openURL
    @Environment(\.scenePhase) private var scenePhase

    private var callerIDStatusColor: Color {
        guard viewModel.isCallerIDSyncEnabled else {
            return BackroomsColor.textMuted
        }
        switch viewModel.callerIDAuthorizationState {
        case .authorized, .limited:
            return BackroomsColor.textExit
        case .notDetermined:
            return BackroomsColor.textAccent
        case .denied, .restricted:
            return BackroomsColor.textRec
        }
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: BackroomsMetrics.space18) {
                // Sharp Yellow Grabber
                HStack {
                    Spacer()
                    Rectangle()
                        .fill(BackroomsColor.bgAccent)
                        .frame(width: 44, height: 3)
                    Spacer()
                }
                .padding(.top, BackroomsMetrics.spaceMD)

                // Header
                HStack {
                    Text("SCHEDULE EXIT CALL")
                        .font(BackroomsFont.sheetHeading)
                        .foregroundStyle(BackroomsColor.textPrimary)
                        .phosphorGlow()
                    Spacer()
                    BackroomsSquareIconButton(
                        systemImage: AppIcon.close.systemName,
                        accessibilityLabelText: "Close"
                    ) {
                        dismiss()
                    }
                }

                // Read-Only Selected Caller Summary
                VStack(alignment: .leading, spacing: BackroomsMetrics.spaceSM) {
                    HStack {
                        HStack(spacing: BackroomsMetrics.spaceSM) {
                            Text(viewModel.levelLabel)
                                .font(BackroomsFont.microTag)
                                .tracking(BackroomsMetrics.trackingMicro)
                                .foregroundStyle(BackroomsColor.textAccent)
                            Text(viewModel.caller.name.uppercased())
                                .font(BackroomsFont.headingMD)
                                .foregroundStyle(BackroomsColor.textPrimary)
                                .lineLimit(1)
                        }
                        Spacer()
                        Text(viewModel.caller.genderAgeTag)
                            .font(BackroomsFont.microTag)
                            .foregroundStyle(BackroomsColor.textMuted)
                    }
                    Text("\"\(viewModel.caller.motivation)\"")
                        .font(BackroomsFont.body)
                        .foregroundStyle(BackroomsColor.textSecondary)
                        .lineLimit(2)
                }
                .padding(BackroomsMetrics.space14)
                .background(BackroomsColor.bgCanvas)
                .overlay(
                    Rectangle()
                        .stroke(BackroomsColor.borderDefault, lineWidth: BackroomsMetrics.strokeThin)
                )

                // Caller ID Contact Sync Strip
                HStack(spacing: BackroomsMetrics.spaceMD) {
                    VStack(alignment: .leading, spacing: BackroomsMetrics.spaceXS) {
                        Text("CALLER ID DISPLAY")
                            .font(BackroomsFont.microTag)
                            .tracking(BackroomsMetrics.trackingMicro)
                            .foregroundStyle(BackroomsColor.textSecondary)

                        Text(viewModel.callerIDStatusLabel)
                            .font(BackroomsFont.microTag)
                            .tracking(BackroomsMetrics.trackingTight)
                            .foregroundStyle(callerIDStatusColor)
                            .lineLimit(1)
                    }

                    Spacer(minLength: BackroomsMetrics.spaceSM)

                    if viewModel.isCallerIDSyncEnabled &&
                        (viewModel.callerIDAuthorizationState == .denied ||
                         viewModel.callerIDAuthorizationState == .restricted),
                       let settingsURL = viewModel.systemSettingsURL {
                        Button("[ SETTINGS ]") {
                            openURL(settingsURL)
                        }
                        .font(BackroomsFont.microTag)
                        .foregroundStyle(BackroomsColor.textAccent)
                        .padding(.horizontal, BackroomsMetrics.space10)
                        .padding(.vertical, BackroomsMetrics.spaceSM)
                        .background(BackroomsColor.bgElevated)
                        .overlay(
                            RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                                .stroke(BackroomsColor.borderStrong, lineWidth: BackroomsMetrics.strokeThin)
                        )
                        .buttonStyle(.plain)
                    } else {
                        Button(viewModel.isCallerIDSyncEnabled ? "[ ON ]" : "[ OFF ]") {
                            Task {
                                await viewModel.toggleCallerIDSync()
                            }
                        }
                        .font(BackroomsFont.microTag)
                        .foregroundStyle(
                            viewModel.isCallerIDSyncEnabled
                                ? BackroomsColor.textOnAccent
                                : BackroomsColor.textSecondary
                        )
                        .padding(.horizontal, BackroomsMetrics.space10)
                        .padding(.vertical, BackroomsMetrics.spaceSM)
                        .background(
                            viewModel.isCallerIDSyncEnabled
                                ? BackroomsColor.bgAccent
                                : BackroomsColor.bgElevated
                        )
                        .overlay(
                            RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                                .stroke(
                                    viewModel.isCallerIDSyncEnabled
                                        ? BackroomsColor.borderStrong
                                        : BackroomsColor.borderDefault,
                                    lineWidth: BackroomsMetrics.strokeThin
                                )
                        )
                        .buttonStyle(.plain)
                    }
                }
                .padding(BackroomsMetrics.spaceMD)
                .background(BackroomsColor.bgCanvas)
                .overlay(
                    Rectangle()
                        .stroke(BackroomsColor.borderDefault, lineWidth: BackroomsMetrics.strokeThin)
                )

                // Delay Grid
                VStack(alignment: .leading, spacing: BackroomsMetrics.space10) {
                    Text("CALL ME IN")
                        .font(BackroomsFont.microTag)
                        .tracking(BackroomsMetrics.trackingMicro)
                        .foregroundStyle(BackroomsColor.textAccent)

                    HStack(spacing: BackroomsMetrics.space10) {
                        ForEach([CallDelayPreset.tenSeconds, .oneMin, .fiveMin]) { preset in
                            BackroomsChip(
                                label: preset.rawValue,
                                isSelected: viewModel.selection == .preset(preset),
                                height: BackroomsMetrics.delayChipHeight
                            ) {
                                viewModel.selectPreset(preset)
                            }
                        }
                    }

                    HStack(spacing: BackroomsMetrics.space10) {
                        ForEach([CallDelayPreset.fifteenMin, .thirtyMin]) { preset in
                            BackroomsChip(
                                label: preset.rawValue,
                                isSelected: viewModel.selection == .preset(preset),
                                height: BackroomsMetrics.delayChipHeight
                            ) {
                                viewModel.selectPreset(preset)
                            }
                        }

                        BackroomsChip(
                            label: "CUSTOM",
                            isSelected: viewModel.selection.isCustom,
                            height: BackroomsMetrics.delayChipHeight
                        ) {
                            viewModel.selectCustom()
                        }
                    }

                    if viewModel.selection.isCustom {
                        CustomDelayPickerView(
                            minutes: viewModel.customMinutes,
                            seconds: viewModel.customSeconds,
                            onAdjustMinutes: { viewModel.adjustCustomMinutes(by: $0) },
                            onAdjustSeconds: { viewModel.adjustCustomSeconds(by: $0) }
                        )
                    }

                    if viewModel.selection.isTenSecondDemo {
                        Text("★ 10S STAGE DEMO PRESET ARMED")
                            .font(BackroomsFont.microTag)
                            .tracking(BackroomsMetrics.trackingMicro)
                            .foregroundStyle(BackroomsColor.textExit)
                    } else if viewModel.selection.isCustom {
                        Text("★ CUSTOM DELAY ARMED · \(viewModel.selection.formattedDuration)")
                            .font(BackroomsFont.microTag)
                            .tracking(BackroomsMetrics.trackingMicro)
                            .foregroundStyle(BackroomsColor.textExit)
                    }
                }

                if let errorMessage = viewModel.errorMessage {
                    BackroomsAlertStrip(message: errorMessage, tone: .danger)
                }

                Button(viewModel.isTriggering ? "[ ARMING EXIT SIGNAL... ]" : "[ TRIGGER EXIT CALL ]") {
                    Task {
                        await viewModel.triggerExitCall {
                            dismiss()
                        }
                    }
                }
                .buttonStyle(BackroomsPrimaryButtonStyle())
                .disabled(viewModel.isTriggering)
            }
            .padding(.horizontal, BackroomsMetrics.spaceXL)
            .padding(.bottom, BackroomsMetrics.spaceXL)
        }
        .background(BackroomsColor.bgSurface)
        .overlay(alignment: .top) {
            Rectangle()
                .fill(BackroomsColor.borderStrong)
                .frame(height: BackroomsMetrics.strokeSheetTop)
        }
        .onAppear {
            viewModel.refreshCallerIDStatus()
        }
        .onChange(of: scenePhase) { _, newPhase in
            if newPhase == .active {
                viewModel.refreshCallerIDStatus()
            }
        }
    }
}

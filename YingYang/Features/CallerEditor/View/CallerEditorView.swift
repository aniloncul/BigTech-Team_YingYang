import SwiftUI

struct CallerEditorView: View {
    @State var viewModel: CallerEditorViewModel
    @Environment(\.dismiss) private var dismiss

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
                        viewModel.cancelPendingTasks()
                        dismiss()
                    }

                    Spacer()

                    Text(viewModel.headerTitle)
                        .font(BackroomsFont.headingMD)
                        .foregroundStyle(BackroomsColor.textPrimary)
                        .phosphorGlow()

                    Spacer()

                    if viewModel.isEditing {
                        BackroomsSquareIconButton(
                            systemImage: AppIcon.trash.systemName,
                            accessibilityLabelText: "Delete Caller"
                        ) {
                            Task {
                                await viewModel.deleteExistingCaller {
                                    dismiss()
                                }
                            }
                        }
                    } else {
                        BackroomsColor.transparent
                            .frame(width: BackroomsMetrics.iconButtonSize, height: BackroomsMetrics.iconButtonSize)
                    }
                }
                .padding(.horizontal, BackroomsMetrics.space20)
                .padding(.vertical, BackroomsMetrics.spaceSM)

                ScrollView {
                    VStack(alignment: .leading, spacing: BackroomsMetrics.spaceLG) {
                        // 1. Caller Name
                        BackroomsTextInputField(
                            label: "CALLER NAME",
                            placeholder: "e.g. Sam (Best Friend)",
                            text: $viewModel.draft.name,
                            isAccentLabel: true,
                            isStrongBorder: true
                        )

                        // 2. Gender
                        VStack(alignment: .leading, spacing: BackroomsMetrics.spaceSM) {
                            Text("GENDER")
                                .font(BackroomsFont.microTag)
                                .tracking(BackroomsMetrics.trackingMicro)
                                .foregroundStyle(BackroomsColor.textSecondary)

                            HStack(spacing: BackroomsMetrics.spaceSM) {
                                ForEach(CallerGender.allCases) { item in
                                    BackroomsChip(label: item.rawValue, isSelected: viewModel.draft.gender == item) {
                                        viewModel.selectGender(item)
                                    }
                                }
                            }
                        }

                        // 3. Age Group
                        VStack(alignment: .leading, spacing: BackroomsMetrics.spaceSM) {
                            Text("AGE GROUP")
                                .font(BackroomsFont.microTag)
                                .tracking(BackroomsMetrics.trackingMicro)
                                .foregroundStyle(BackroomsColor.textSecondary)

                            HStack(spacing: BackroomsMetrics.spaceSM) {
                                ForEach(CallerAge.allCases) { item in
                                    BackroomsChip(label: item.rawValue, isSelected: viewModel.draft.age == item) {
                                        viewModel.selectAge(item)
                                    }
                                }
                            }
                        }

                        // 4. Horizontal Scrollable Urgent/Panicked Voice Cards
                        VStack(alignment: .leading, spacing: BackroomsMetrics.spaceSM) {
                            HStack {
                                Text("VOICE · TAP TO PREVIEW")
                                    .font(BackroomsFont.microTag)
                                    .tracking(BackroomsMetrics.trackingMicro)
                                    .foregroundStyle(BackroomsColor.textSecondary)

                                Spacer()

                                Text("SWIPE →")
                                    .font(BackroomsFont.microTag)
                                    .tracking(BackroomsMetrics.trackingMicro)
                                    .foregroundStyle(BackroomsColor.textAccent)
                            }

                            ScrollView(.horizontal, showsIndicators: false) {
                                LazyHStack(spacing: BackroomsMetrics.space10) {
                                    ForEach(VoiceUrgency.carouselOptions) { option in
                                        VoicePreviewCardView(
                                            voice: option,
                                            isSelected: viewModel.draft.voice == option,
                                            isLoading: viewModel.loadingVoicePreview == option,
                                            isPlaying: viewModel.playingVoicePreview == option,
                                            onSelect: { viewModel.selectVoice(option) },
                                            onTogglePreview: { viewModel.toggleVoicePreview(option) }
                                        )
                                    }
                                }
                            }
                        }

                        // 5. Motivation / Direction + Gemini Suggestion (with Tavily Local News)
                        VStack(alignment: .leading, spacing: BackroomsMetrics.spaceSM) {
                            BackroomsMultilineEditor(
                                label: "MOTIVATION / DIRECTION",
                                placeholder: viewModel.isGeneratingMotivation
                                    ? (
                                        viewModel.isScanningLocalNews
                                            ? "Scanning local news & drafting a scenario..."
                                            : "Gemini is drafting a scenario for this caller..."
                                    )
                                    : "Tell me your car just broke down two blocks away in the rain and I need to come pick you up right now.",
                                text: $viewModel.draft.motivation
                            )

                            if let headline = viewModel.groundedNewsHeadline, !headline.isEmpty {
                                HStack(alignment: .top, spacing: BackroomsMetrics.spaceSM) {
                                    Image(systemName: AppIcon.language.systemName)
                                        .font(BackroomsFont.iconCompact)
                                        .foregroundStyle(BackroomsColor.textExit)

                                    VStack(alignment: .leading, spacing: BackroomsMetrics.spaceXS) {
                                        Text("LOCAL NEWS MATCH · \((viewModel.groundedNewsCity ?? "LOCAL").uppercased())")
                                            .font(BackroomsFont.microTag)
                                            .tracking(BackroomsMetrics.trackingMicro)
                                            .foregroundStyle(BackroomsColor.textExit)

                                        Text(headline)
                                            .font(BackroomsFont.body)
                                            .foregroundStyle(BackroomsColor.textSecondary)
                                            .lineLimit(2)
                                    }

                                    Spacer(minLength: 0)
                                }
                                .padding(.horizontal, BackroomsMetrics.spaceMD)
                                .padding(.vertical, BackroomsMetrics.spaceSM)
                                .background(BackroomsColor.bgSurface)
                                .overlay(
                                    RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                                        .stroke(BackroomsColor.textExit.opacity(0.45), lineWidth: BackroomsMetrics.strokeThin)
                                )
                            }

                            Button {
                                viewModel.generateNewMotivation()
                            } label: {
                                HStack(spacing: BackroomsMetrics.spaceXS) {
                                    Image(systemName: AppIcon.sparkle.systemName)
                                        .font(BackroomsFont.iconCompact)
                                    Text(
                                        viewModel.isGeneratingMotivation
                                            ? (
                                                viewModel.isScanningLocalNews
                                                    ? "[ SCANNING NEWS... ]"
                                                    : "[ GENERATING... ]"
                                            )
                                            : "[ GENERATE NEW MOTIVATION ]"
                                    )
                                }
                            }
                            .buttonStyle(BackroomsSecondaryButtonStyle())
                            .disabled(viewModel.isGeneratingMotivation)
                            .accessibilityLabel("Generate new motivation")
                        }
                    }
                    .padding(.horizontal, BackroomsMetrics.spaceXL)
                    .padding(.top, BackroomsMetrics.spaceSM)
                    .padding(.bottom, BackroomsMetrics.spaceLG)
                }
                .scrollDismissesKeyboard(.interactively)

                // Sticky Bottom Save
                VStack(spacing: 0) {
                    Rectangle()
                        .fill(BackroomsColor.borderDefault)
                        .frame(height: BackroomsMetrics.strokeThin)

                    Button(viewModel.isSaving ? "[ SAVING... ]" : "[ SAVE CALLER ]") {
                        Task {
                            await viewModel.saveCaller {
                                dismiss()
                            }
                        }
                    }
                    .buttonStyle(BackroomsPrimaryButtonStyle())
                    .disabled(!viewModel.canSave)
                    .padding(.horizontal, BackroomsMetrics.spaceXL)
                    .padding(.top, BackroomsMetrics.spaceMD)
                    .padding(.bottom, BackroomsMetrics.space20)
                }
                .background(BackroomsColor.bgCanvas)
            }
        }
        .toolbar(.hidden, for: .navigationBar)
        .task {
            viewModel.onAppearIfNeeded()
        }
        .onChange(of: viewModel.draft.motivation) { _, newValue in
            viewModel.onMotivationTextChanged(newValue)
        }
        .onDisappear {
            viewModel.cancelPendingTasks()
        }
    }
}

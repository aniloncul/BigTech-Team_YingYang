import SwiftUI

struct PersonaLibraryView: View {
    @State var viewModel: PersonaLibraryViewModel
    let onSelectCallerForSchedule: (BackroomsCaller, String) -> Void
    let onCreateCaller: () -> Void
    let onEditCaller: (BackroomsCaller) -> Void
    let onOpenSettings: () -> Void

    var body: some View {
        ZStack {
            BackroomsBackground()

            VStack(spacing: 0) {
                FootageHUDBar()

                // Compact Logo + Settings Top Bar
                HStack {
                    HStack(spacing: BackroomsMetrics.space10) {
                        InfiniteCorridorLogo(size: 34)
                        Text(AppBrand.current.workingName)
                            .font(BackroomsFont.headingLG)
                            .foregroundStyle(BackroomsColor.textPrimary)
                            .phosphorGlow()
                    }
                    Spacer()
                    BackroomsSquareIconButton(
                        systemImage: AppIcon.settings.systemName,
                        accessibilityLabelText: "Settings",
                        action: onOpenSettings
                    )
                }
                .padding(.horizontal, BackroomsMetrics.spaceXL)
                .padding(.vertical, BackroomsMetrics.space10)

                ScrollView {
                    VStack(spacing: BackroomsMetrics.space10) {
                        HUDPromptStrip(leftText: "TAP CALLER TO ESCAPE ROOM", rightText: "LVL 00")

                        if viewModel.rowItems.isEmpty {
                            BackroomsSurfaceCard {
                                Text("NO CALLERS REGISTERED")
                                    .font(BackroomsFont.headingMD)
                                    .foregroundStyle(BackroomsColor.textPrimary)
                                Text("Create your first AI caller persona below to trigger an exit call.")
                                    .font(BackroomsFont.body)
                                    .foregroundStyle(BackroomsColor.textSecondary)
                            }
                        } else {
                            ForEach(viewModel.rowItems) { item in
                                PersonaLibraryCardView(
                                    levelLabel: item.levelLabel,
                                    caller: item.caller,
                                    onTapCard: {
                                        onSelectCallerForSchedule(item.caller, item.levelLabel)
                                    },
                                    onEdit: {
                                        onEditCaller(item.caller)
                                    },
                                    onDelete: {
                                        Task {
                                            await viewModel.deleteCaller(item.caller)
                                        }
                                    }
                                )
                            }
                        }
                    }
                    .padding(.horizontal, BackroomsMetrics.spaceXL)
                    .padding(.top, BackroomsMetrics.spaceSM)
                    .padding(.bottom, BackroomsMetrics.spaceLG)
                }
                .refreshable {
                    await viewModel.loadCallers()
                }

                // Sticky Bottom CTA
                VStack(spacing: 0) {
                    Rectangle()
                        .fill(BackroomsColor.borderDefault)
                        .frame(height: BackroomsMetrics.strokeThin)

                    Button("[ + NEW CALLER ]", action: onCreateCaller)
                        .buttonStyle(BackroomsPrimaryButtonStyle())
                        .padding(.horizontal, BackroomsMetrics.spaceXL)
                        .padding(.top, BackroomsMetrics.spaceMD)
                        .padding(.bottom, BackroomsMetrics.space20)
                }
                .background(BackroomsColor.bgCanvas)
            }
        }
        .toolbar(.hidden, for: .navigationBar)
        .task {
            await viewModel.loadCallers()
        }
    }
}

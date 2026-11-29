import SwiftUI

struct ActiveCountdownView: View {
    @State var viewModel: ActiveCountdownViewModel

    var body: some View {
        TimelineView(.periodic(from: .now, by: 0.25)) { context in
            let snapshot = viewModel.snapshot(at: context.date)

            ZStack {
                BackroomsBackground()

                VStack(spacing: 0) {
                    FootageHUDBar()

                    Spacer()

                    VStack(spacing: BackroomsMetrics.space22) {
                        CountdownViewfinderCard(
                            callerUpperName: viewModel.callerDisplayName,
                            snapshot: snapshot
                        )

                        // Instruction HUD Box
                        VStack(alignment: .leading, spacing: BackroomsMetrics.spaceSM) {
                            Text("< LOCK PHONE & PLACE ON TABLE")
                                .font(BackroomsFont.labelMedium)
                                .foregroundStyle(BackroomsColor.textPrimary)
                            Text("< ANSWER NORMALLY — AI TAKES OVER")
                                .font(BackroomsFont.body)
                                .foregroundStyle(BackroomsColor.textSecondary)
                            if let syncedName = viewModel.syncedCallerIDName {
                                Text("< CALLER ID ARMED: \(syncedName.uppercased())")
                                    .font(BackroomsFont.microTag)
                                    .tracking(BackroomsMetrics.trackingMicro)
                                    .foregroundStyle(BackroomsColor.textExit)
                            }
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(BackroomsMetrics.spaceLG)
                        .background(BackroomsColor.bgSurface)
                        .overlay(
                            Rectangle()
                                .stroke(BackroomsColor.borderDefault, lineWidth: BackroomsMetrics.strokeThin)
                        )
                    }
                    .padding(.horizontal, BackroomsMetrics.spaceXL)

                    Spacer()

                    VStack(spacing: BackroomsMetrics.spaceSM) {
                        Button(viewModel.isAborting ? "ABORTING..." : "ABORT EXIT CALL") {
                            Task {
                                await viewModel.abortCall()
                            }
                        }
                        .buttonStyle(BackroomsAbortButtonStyle())
                        .disabled(viewModel.isAborting)

                        Text("PLANS CHANGED? CANCEL ANYTIME BEFORE RING")
                            .font(BackroomsFont.microTag)
                            .tracking(BackroomsMetrics.trackingTight)
                            .foregroundStyle(BackroomsColor.textMuted)
                    }
                    .padding(.horizontal, BackroomsMetrics.spaceXL)
                    .padding(.bottom, BackroomsMetrics.space20)
                }
            }
            .onChange(of: snapshot.remainingSeconds) { _, newValue in
                if newValue == 0 {
                    viewModel.handleCountdownZeroIfNeeded()
                }
            }
        }
    }
}

import SwiftUI

struct BackendModeCard: View {
    let selectedMode: BackendMode
    @Binding var baseURLString: String
    let onSelectMode: (BackendMode) -> Void
    let onApplyURL: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: BackroomsMetrics.spaceMD) {
            HUDPromptStrip(
                leftText: "BACKEND ENVIRONMENT",
                rightText: selectedMode == .live ? "LIVE API" : "SIMULATED",
                rightColor: selectedMode == .live ? BackroomsColor.textExit : BackroomsColor.textAccent
            )

            BackroomsSurfaceCard {
                Text("Toggle between offline demo simulation and your local or staging FastAPI server.")
                    .font(BackroomsFont.body)
                    .foregroundStyle(BackroomsColor.textSecondary)

                HStack(spacing: BackroomsMetrics.spaceSM) {
                    ForEach(BackendMode.allCases) { mode in
                        BackroomsChip(
                            label: mode == .simulated ? "SIMULATED" : "LIVE BACKEND",
                            isSelected: selectedMode == mode,
                            height: BackroomsMetrics.chipHeight
                        ) {
                            onSelectMode(mode)
                        }
                    }
                }

                if selectedMode == .live {
                    BackroomsTextInputField(
                        label: "FASTAPI BASE URL",
                        placeholder: "http://127.0.0.1:8000",
                        text: $baseURLString,
                        isAccentLabel: true,
                        isStrongBorder: true,
                        keyboardType: .URL,
                        helperText: "Use http://127.0.0.1:8000 on iOS Simulator or your staging HTTPS URL."
                    )

                    Button("[ APPLY BACKEND URL ]", action: onApplyURL)
                        .buttonStyle(BackroomsSecondaryButtonStyle())
                }
            }
        }
    }
}

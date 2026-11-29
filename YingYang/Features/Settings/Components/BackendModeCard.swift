import SwiftUI

struct BackendModeCard: View {
    let selectedMode: BackendMode
    @Binding var baseURLString: String
    var isApplying: Bool = false
    var statusMessage: String? = nil
    var statusTone: BackroomsAlertStrip.Tone = .exit
    var showLoopbackWarning: Bool = false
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
                Text("Connect your physical iPhone via your Mac LAN IP or HTTPS tunnel URL, or switch to offline demo mode.")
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
                        .disabled(isApplying)
                    }
                }

                if selectedMode == .live {
                    BackroomsTextInputField(
                        label: "FASTAPI BASE URL",
                        placeholder: AppEnvironment.defaultLiveBaseURLString,
                        text: $baseURLString,
                        isAccentLabel: true,
                        isStrongBorder: true,
                        keyboardType: .URL,
                        helperText: "Simulator: http://127.0.0.1:8000 · iPhone: Mac LAN IP (http://192.168.x.x:8000) or HTTPS tunnel URL."
                    )

                    if showLoopbackWarning {
                        BackroomsAlertStrip(
                            message: "127.0.0.1 points to this iPhone, not your Mac. Use your Mac's Wi-Fi IP or HTTPS tunnel URL.",
                            tone: .accent
                        )
                    }

                    Button(isApplying ? "[ CONNECTING... ]" : "[ APPLY & TEST CONNECTION ]", action: onApplyURL)
                        .buttonStyle(BackroomsSecondaryButtonStyle())
                        .disabled(isApplying)
                }

                if let statusMessage {
                    BackroomsAlertStrip(message: statusMessage, tone: statusTone)
                }
            }
        }
    }
}

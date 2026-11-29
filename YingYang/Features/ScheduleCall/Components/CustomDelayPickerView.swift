import SwiftUI

struct CustomDelayPickerView: View {
    let minutes: Int
    let seconds: Int
    let onAdjustMinutes: (Int) -> Void
    let onAdjustSeconds: (Int) -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: BackroomsMetrics.spaceSM) {
            HStack {
                Text("CUSTOM DELAY")
                    .font(BackroomsFont.microTag)
                    .tracking(BackroomsMetrics.trackingMicro)
                    .foregroundStyle(BackroomsColor.textAccent)
                Spacer()
                Text(String(format: "%02d:%02d", minutes, seconds))
                    .font(BackroomsFont.hudStamp)
                    .foregroundStyle(BackroomsColor.textPrimary)
                    .monospacedDigit()
            }

            HStack(spacing: BackroomsMetrics.spaceSM) {
                BackroomsChip(label: "-1M", isSelected: false, height: BackroomsMetrics.chipHeight) {
                    onAdjustMinutes(-1)
                }
                BackroomsChip(label: "+1M", isSelected: false, height: BackroomsMetrics.chipHeight) {
                    onAdjustMinutes(1)
                }
                BackroomsChip(label: "-15S", isSelected: false, height: BackroomsMetrics.chipHeight) {
                    onAdjustSeconds(-15)
                }
                BackroomsChip(label: "+15S", isSelected: false, height: BackroomsMetrics.chipHeight) {
                    onAdjustSeconds(15)
                }
            }
        }
        .padding(BackroomsMetrics.spaceMD)
        .background(BackroomsColor.bgCanvas)
        .overlay(
            Rectangle()
                .stroke(BackroomsColor.borderStrong, lineWidth: BackroomsMetrics.strokeThin)
        )
    }
}

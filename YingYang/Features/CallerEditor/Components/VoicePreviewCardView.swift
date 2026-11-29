import SwiftUI

struct VoicePreviewCardView: View {
    let voice: VoiceUrgency
    let isSelected: Bool
    var isLoading: Bool = false
    let isPlaying: Bool
    let onSelect: () -> Void
    let onTogglePreview: () -> Void

    private var isActive: Bool {
        isLoading || isPlaying
    }

    private var statusSubtitle: String {
        if isLoading { return "SYNTHESIZING..." }
        if isPlaying { return "PLAYING · HD" }
        return voice.shortSubtitle
    }

    var body: some View {
        VStack(alignment: .leading, spacing: BackroomsMetrics.space10) {
            HStack {
                Button(action: onTogglePreview) {
                    Image(systemName: isActive ? AppIcon.stop.systemName : AppIcon.play.systemName)
                        .font(BackroomsFont.iconCompact)
                        .foregroundStyle(isActive ? BackroomsColor.textOnAccent : BackroomsColor.textPrimary)
                        .frame(width: 30, height: 30)
                        .background(isActive ? BackroomsColor.bgAccent : BackroomsColor.bgElevated)
                        .overlay(
                            RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                                .stroke(
                                    isActive ? BackroomsColor.borderStrong : BackroomsColor.borderDefault,
                                    lineWidth: BackroomsMetrics.strokeThin
                                )
                        )
                }
                .buttonStyle(.plain)
                .accessibilityLabel(isActive ? "Stop \(voice.rawValue) preview" : "Play \(voice.rawValue) preview")

                Spacer()

                if isPlaying {
                    BackroomsVoiceEqualizer()
                }
            }

            VStack(alignment: .leading, spacing: BackroomsMetrics.spaceXXS) {
                Text(voice.rawValue)
                    .font(BackroomsFont.labelBold)
                    .foregroundStyle(isSelected ? BackroomsColor.textAccent : BackroomsColor.textPrimary)

                Text(statusSubtitle)
                    .font(BackroomsFont.microTag)
                    .foregroundStyle(isActive ? BackroomsColor.textPrimary : BackroomsColor.textMuted)
            }
        }
        .padding(BackroomsMetrics.spaceMD)
        .frame(width: BackroomsMetrics.voiceCardWidth, height: BackroomsMetrics.voiceCardHeight, alignment: .leading)
        .background(isSelected ? BackroomsColor.bgElevated : BackroomsColor.bgSurface)
        .overlay(
            RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                .stroke(
                    isSelected ? BackroomsColor.borderStrong : BackroomsColor.borderDefault,
                    lineWidth: isSelected ? BackroomsMetrics.strokeStrong : BackroomsMetrics.strokeThin
                )
        )
        .contentShape(Rectangle())
        .onTapGesture(perform: onSelect)
    }
}

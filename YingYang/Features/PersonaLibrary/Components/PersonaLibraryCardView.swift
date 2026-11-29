import SwiftUI

struct PersonaLibraryCardView: View {
    let levelLabel: String
    let caller: BackroomsCaller
    let onTapCard: () -> Void
    let onEdit: () -> Void
    let onDelete: () -> Void

    var body: some View {
        Button(action: onTapCard) {
            VStack(alignment: .leading, spacing: BackroomsMetrics.spaceSM) {
                HStack {
                    HStack(spacing: BackroomsMetrics.spaceSM) {
                        Text(levelLabel)
                            .font(BackroomsFont.microTag)
                            .tracking(BackroomsMetrics.trackingMicro)
                            .foregroundStyle(BackroomsColor.textAccent)

                        Text(caller.name.uppercased())
                            .font(BackroomsFont.headingMD)
                            .foregroundStyle(BackroomsColor.textPrimary)
                            .lineLimit(1)
                    }

                    Spacer()

                    Menu {
                        Button("Edit Caller", systemImage: AppIcon.pencil.systemName, action: onEdit)
                        Button("Delete Caller", systemImage: AppIcon.trash.systemName, role: .destructive, action: onDelete)
                    } label: {
                        Text("[...]")
                            .font(BackroomsFont.microTag)
                            .foregroundStyle(BackroomsColor.textMuted)
                            .padding(.vertical, BackroomsMetrics.spaceXS)
                            .padding(.leading, BackroomsMetrics.spaceSM)
                    }
                }

                Text("\"\(caller.motivation)\"")
                    .font(BackroomsFont.body)
                    .foregroundStyle(BackroomsColor.textSecondary)
                    .multilineTextAlignment(.leading)
                    .lineLimit(2)

                HStack {
                    Text(caller.voiceMetaTag)
                        .font(BackroomsFont.microTag)
                        .tracking(BackroomsMetrics.trackingTight)
                        .foregroundStyle(BackroomsColor.textPrimary)
                        .padding(.horizontal, BackroomsMetrics.spaceSM)
                        .padding(.vertical, BackroomsMetrics.spaceXS)
                        .background(BackroomsColor.bgElevated)
                        .overlay(
                            Rectangle()
                                .stroke(BackroomsColor.borderDefault, lineWidth: BackroomsMetrics.strokeThin)
                        )

                    Spacer()

                    Text("EXIT →")
                        .font(BackroomsFont.microTag)
                        .tracking(BackroomsMetrics.trackingMicro)
                        .foregroundStyle(BackroomsColor.textExit)
                }
            }
            .padding(.horizontal, BackroomsMetrics.spaceLG)
            .padding(.vertical, BackroomsMetrics.spaceMD)
            .background(BackroomsColor.bgSurface)
            .overlay(
                RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                    .stroke(BackroomsColor.borderDefault, lineWidth: BackroomsMetrics.strokeThin)
            )
        }
        .buttonStyle(.plain)
    }
}

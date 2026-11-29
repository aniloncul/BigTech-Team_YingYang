import SwiftUI

struct CountdownViewfinderCard: View {
    let callerUpperName: String
    let snapshot: CountdownSnapshot

    var body: some View {
        VStack(spacing: BackroomsMetrics.space18) {
            HStack(spacing: BackroomsMetrics.spaceSM) {
                Circle()
                    .fill(BackroomsColor.bgExit)
                    .frame(width: 7, height: 7)
                Text(snapshot.isRinging ? "EXIT SIGNAL RINGING" : "EXIT SIGNAL ARMED")
                    .font(BackroomsFont.microTag)
                    .tracking(BackroomsMetrics.trackingMicro)
                    .foregroundStyle(BackroomsColor.textExit)
            }
            .padding(.horizontal, BackroomsMetrics.spaceMD)
            .padding(.vertical, BackroomsMetrics.spaceXS)
            .background(BackroomsColor.bgSurface)
            .overlay(
                Rectangle()
                    .stroke(BackroomsColor.bgExit, lineWidth: BackroomsMetrics.strokeThin)
            )

            InfiniteCorridorLogo(size: 84)
                .phosphorGlow()

            Text("\(callerUpperName) CALLING IN")
                .font(BackroomsFont.microTag)
                .tracking(BackroomsMetrics.trackingMicro)
                .foregroundStyle(BackroomsColor.textSecondary)

            Text(snapshot.formattedMMSS)
                .font(BackroomsFont.tapeHero(84))
                .foregroundStyle(BackroomsColor.textAccent)
                .monospacedDigit()
                .phosphorGlow()

            VHSSegmentedMeter(progress: snapshot.progress)
        }
        .padding(.vertical, BackroomsMetrics.space26)
        .padding(.horizontal, BackroomsMetrics.space20)
        .frame(maxWidth: .infinity)
        .overlay(
            ViewfinderBrackets(cornerLength: 20)
                .stroke(BackroomsColor.borderStrong, lineWidth: BackroomsMetrics.strokeViewfinder)
        )
    }
}

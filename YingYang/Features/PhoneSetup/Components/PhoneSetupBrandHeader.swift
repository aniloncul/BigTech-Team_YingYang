import SwiftUI

struct PhoneSetupBrandHeader: View {
    var body: some View {
        HStack(spacing: BackroomsMetrics.space14) {
            InfiniteCorridorLogo(size: 56)
                .phosphorGlow()

            VStack(alignment: .leading, spacing: BackroomsMetrics.spaceXXS) {
                Text(AppBrand.current.workingName)
                    .font(BackroomsFont.logoWordmark)
                    .foregroundStyle(BackroomsColor.textPrimary)
                    .phosphorGlow()

                Text(AppBrand.current.tagline)
                    .font(BackroomsFont.microTag)
                    .tracking(BackroomsMetrics.trackingMicro)
                    .foregroundStyle(BackroomsColor.textAccent)
            }
        }
    }
}

import SwiftUI

struct ScheduleCallPresentationView: View {
    let viewModel: ScheduleCallViewModel

    var body: some View {
        ScheduleCallSheetView(viewModel: viewModel)
            .presentationDetents([.fraction(0.68), .large])
            .presentationDragIndicator(.hidden)
            .presentationBackground(BackroomsColor.bgSurface)
    }
}

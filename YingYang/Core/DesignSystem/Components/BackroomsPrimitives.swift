import SwiftUI
import UIKit

// MARK: - VHS Glow Effects

extension View {
    func phosphorGlow(radius: CGFloat = 14) -> some View {
        self.shadow(color: BackroomsColor.bgAccent.opacity(0.35), radius: radius, x: 0, y: 0)
    }

    func recGlow(radius: CGFloat = 8) -> some View {
        self.shadow(color: BackroomsColor.bgDanger.opacity(0.55), radius: radius, x: 0, y: 0)
    }
}

// MARK: - Found-Footage Background (Dropped Ceiling Grid + VHS Scanlines + Fluorescent Wash)

struct BackroomsBackground: View {
    var body: some View {
        ZStack(alignment: .top) {
            BackroomsColor.bgCanvas
                .ignoresSafeArea()

            Canvas { context, size in
                let gridStep: CGFloat = 48
                var gridPath = Path()
                var x: CGFloat = gridStep
                while x < size.width {
                    gridPath.move(to: CGPoint(x: x, y: 0))
                    gridPath.addLine(to: CGPoint(x: x, y: size.height))
                    x += gridStep
                }
                var y: CGFloat = gridStep
                while y < size.height {
                    gridPath.move(to: CGPoint(x: 0, y: y))
                    gridPath.addLine(to: CGPoint(x: size.width, y: y))
                    y += gridStep
                }
                context.stroke(gridPath, with: .color(BackroomsColor.bgAccent.opacity(0.05)), lineWidth: 1)

                var scanPath = Path()
                var sy: CGFloat = 4
                while sy < size.height {
                    scanPath.move(to: CGPoint(x: 0, y: sy))
                    scanPath.addLine(to: CGPoint(x: size.width, y: sy))
                    sy += 10
                }
                context.stroke(scanPath, with: .color(BackroomsColor.scanlineDark), lineWidth: 1)
            }
            .ignoresSafeArea()
            .allowsHitTesting(false)

            LinearGradient(
                colors: [BackroomsColor.bgAccent.opacity(0.13), BackroomsColor.transparent],
                startPoint: .top,
                endPoint: .bottom
            )
            .frame(height: 150)
            .ignoresSafeArea(edges: .top)
            .allowsHitTesting(false)
        }
    }
}

// MARK: - Concept 01 Logo: Infinite Corridor (Bundled SVG Asset + Pure SwiftUI Vector Fallback)

struct InfiniteCorridorLogo: View {
    var size: CGFloat = 34

    var body: some View {
        Group {
            if UIImage(named: "InfiniteCorridorLogo") != nil {
                Image("InfiniteCorridorLogo")
                    .resizable()
                    .scaledToFit()
            } else {
                Canvas { ctx, canvasSize in
                    let s = min(canvasSize.width, canvasSize.height) / 64.0
                    func pt(_ x: CGFloat, _ y: CGFloat) -> CGPoint { CGPoint(x: x * s, y: y * s) }
                    func rect(_ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ h: CGFloat) -> CGRect {
                        CGRect(x: x * s, y: y * s, width: w * s, height: h * s)
                    }

                    ctx.fill(Path(rect(2, 2, 60, 60)), with: .color(BackroomsColor.bgCanvas))
                    ctx.stroke(Path(rect(2, 2, 60, 60)), with: .color(BackroomsColor.bgAccent), lineWidth: max(1.2, 2 * s))

                    var diag = Path()
                    diag.move(to: pt(2, 2));   diag.addLine(to: pt(23, 20))
                    diag.move(to: pt(62, 2));  diag.addLine(to: pt(41, 20))
                    diag.move(to: pt(2, 62));  diag.addLine(to: pt(23, 52))
                    diag.move(to: pt(62, 62)); diag.addLine(to: pt(41, 52))
                    ctx.stroke(diag, with: .color(BackroomsColor.corridorDeep), lineWidth: max(0.8, 1.2 * s))

                    ctx.stroke(Path(rect(9, 8, 46, 50)), with: .color(BackroomsColor.corridorMid), lineWidth: max(1, 1.5 * s))
                    ctx.stroke(Path(rect(16, 14, 32, 40)), with: .color(BackroomsColor.corridorLight), lineWidth: max(1, 1.5 * s))

                    ctx.fill(Path(rect(23, 20, 18, 32)), with: .color(BackroomsColor.bgAccent))
                    ctx.fill(Path(rect(27, 25, 10, 27)), with: .color(BackroomsColor.bgCanvas))
                    ctx.fill(Path(rect(26, 10, 12, 2.5)), with: .color(BackroomsColor.textPrimary))
                }
            }
        }
        .frame(width: size, height: size)
        .accessibilityLabel("Backrooms Corridor Logo")
    }
}

// MARK: - Viewfinder Corner Brackets (Countdown Screen)

struct ViewfinderBrackets: Shape {
    var cornerLength: CGFloat = 20

    func path(in rect: CGRect) -> Path {
        var p = Path()
        let l = cornerLength
        // Top-left
        p.move(to: CGPoint(x: rect.minX, y: rect.minY + l))
        p.addLine(to: CGPoint(x: rect.minX, y: rect.minY))
        p.addLine(to: CGPoint(x: rect.minX + l, y: rect.minY))
        // Top-right
        p.move(to: CGPoint(x: rect.maxX - l, y: rect.minY))
        p.addLine(to: CGPoint(x: rect.maxX, y: rect.minY))
        p.addLine(to: CGPoint(x: rect.maxX, y: rect.minY + l))
        // Bottom-right
        p.move(to: CGPoint(x: rect.maxX, y: rect.maxY - l))
        p.addLine(to: CGPoint(x: rect.maxX, y: rect.maxY))
        p.addLine(to: CGPoint(x: rect.maxX - l, y: rect.maxY))
        // Bottom-left
        p.move(to: CGPoint(x: rect.minX + l, y: rect.maxY))
        p.addLine(to: CGPoint(x: rect.minX, y: rect.maxY))
        p.addLine(to: CGPoint(x: rect.minX, y: rect.maxY - l))
        return p
    }
}

// MARK: - Found-Footage HUD Chrome & Strips

struct FootageHUDBar: View {
    var cameraLabel: String = "CAM_00"
    @State private var blink = true

    var body: some View {
        TimelineView(.periodic(from: .now, by: 30)) { context in
            HStack {
                HStack(spacing: 6) {
                    Circle()
                        .fill(BackroomsColor.bgDanger)
                        .frame(width: 8, height: 8)
                        .opacity(blink ? 1.0 : 0.25)
                        .recGlow()
                    Text("REC  \(cameraLabel)")
                        .font(BackroomsFont.hudStamp)
                        .tracking(BackroomsMetrics.trackingHUD)
                        .foregroundStyle(BackroomsColor.textRec)
                }
                Spacer()
                Text("SP  \(Self.formatTime(context.date))")
                    .font(BackroomsFont.hudStamp)
                    .tracking(BackroomsMetrics.trackingHUD)
                    .foregroundStyle(BackroomsColor.textSecondary)
            }
            .padding(.horizontal, BackroomsMetrics.space20)
            .padding(.vertical, BackroomsMetrics.spaceSM)
        }
        .onAppear {
            withAnimation(.easeInOut(duration: 0.9).repeatForever(autoreverses: true)) {
                blink.toggle()
            }
        }
    }

    private static func formatTime(_ date: Date) -> String {
        let formatter = DateFormatter()
        formatter.dateFormat = "HH:mm"
        return formatter.string(from: date)
    }
}

struct HUDPromptStrip: View {
    let leftText: String
    let rightText: String
    var rightColor: Color = BackroomsColor.textAccent

    var body: some View {
        HStack {
            Text("< \(leftText)")
                .font(BackroomsFont.microTag)
                .tracking(BackroomsMetrics.trackingMicro)
                .foregroundStyle(BackroomsColor.textPrimary)
            Spacer()
            Text(rightText)
                .font(BackroomsFont.microTag)
                .tracking(BackroomsMetrics.trackingMicro)
                .foregroundStyle(rightColor)
        }
        .padding(.horizontal, BackroomsMetrics.space10)
        .padding(.vertical, BackroomsMetrics.spaceSM)
        .background(BackroomsColor.bgElevated)
        .overlay(Rectangle().stroke(BackroomsColor.borderDefault, lineWidth: BackroomsMetrics.strokeThin))
    }
}

struct BackroomsAlertStrip: View {
    enum Tone {
        case exit
        case accent
        case danger

        var color: Color {
            switch self {
            case .exit: BackroomsColor.textExit
            case .accent: BackroomsColor.textAccent
            case .danger: BackroomsColor.textRec
            }
        }
    }

    let message: String
    var tone: Tone = .danger

    var body: some View {
        HStack(alignment: .top, spacing: BackroomsMetrics.spaceSM) {
            Circle()
                .fill(tone.color)
                .frame(width: 6, height: 6)
                .padding(.top, 5)
            Text(message)
                .font(BackroomsFont.body)
                .foregroundStyle(tone.color)
                .multilineTextAlignment(.leading)
            Spacer(minLength: 0)
        }
        .padding(BackroomsMetrics.spaceMD)
        .background(BackroomsColor.bgSurface)
        .overlay(
            RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                .stroke(tone.color, lineWidth: BackroomsMetrics.strokeThin)
        )
    }
}

// MARK: - Sharp Backrooms Buttons & Chips

struct BackroomsPrimaryButtonStyle: ButtonStyle {
    @Environment(\.isEnabled) private var isEnabled

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(BackroomsFont.labelBold)
            .foregroundStyle(isEnabled ? BackroomsColor.textOnAccent : BackroomsColor.textMuted)
            .frame(maxWidth: .infinity)
            .frame(height: BackroomsMetrics.controlHeight)
            .background(isEnabled ? BackroomsColor.bgAccent : BackroomsColor.bgElevated)
            .overlay(
                RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                    .stroke(
                        isEnabled ? BackroomsColor.borderStrong : BackroomsColor.borderDefault,
                        lineWidth: BackroomsMetrics.strokeStrong
                    )
            )
            .clipShape(RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS))
            .opacity(configuration.isPressed ? 0.85 : 1.0)
            .shadow(color: isEnabled ? BackroomsColor.bgAccent.opacity(0.35) : BackroomsColor.transparent, radius: 14)
    }
}

struct BackroomsSecondaryButtonStyle: ButtonStyle {
    @Environment(\.isEnabled) private var isEnabled

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(BackroomsFont.labelMedium)
            .foregroundStyle(isEnabled ? BackroomsColor.textPrimary : BackroomsColor.textMuted)
            .frame(maxWidth: .infinity)
            .frame(height: BackroomsMetrics.chipHeight)
            .background(BackroomsColor.bgElevated)
            .overlay(
                RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                    .stroke(
                        isEnabled ? BackroomsColor.borderStrong : BackroomsColor.borderDefault,
                        lineWidth: BackroomsMetrics.strokeThin
                    )
            )
            .clipShape(RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS))
            .opacity(configuration.isPressed ? 0.82 : 1.0)
    }
}

struct BackroomsAbortButtonStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(BackroomsFont.labelBold)
            .foregroundStyle(BackroomsColor.textRec)
            .frame(maxWidth: .infinity)
            .frame(height: BackroomsMetrics.controlHeight)
            .background(BackroomsColor.bgSurface)
            .overlay(
                RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                    .stroke(BackroomsColor.borderRec, lineWidth: BackroomsMetrics.strokeStrong)
            )
            .clipShape(RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS))
            .opacity(configuration.isPressed ? 0.78 : 1.0)
    }
}

struct BackroomsSquareIconButton: View {
    let systemImage: String
    var accessibilityLabelText: String = ""
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            Image(systemName: systemImage)
                .font(.system(size: 16, weight: .semibold))
                .foregroundStyle(BackroomsColor.textPrimary)
                .frame(width: BackroomsMetrics.iconButtonSize, height: BackroomsMetrics.iconButtonSize)
                .background(BackroomsColor.bgSurface)
                .overlay(
                    RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                        .stroke(BackroomsColor.borderDefault, lineWidth: BackroomsMetrics.strokeThin)
                )
        }
        .accessibilityLabel(accessibilityLabelText.isEmpty ? systemImage : accessibilityLabelText)
    }
}

struct BackroomsChip: View {
    let label: String
    let isSelected: Bool
    var height: CGFloat = BackroomsMetrics.chipHeight
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            Text(label)
                .font(BackroomsFont.labelMedium)
                .foregroundStyle(isSelected ? BackroomsColor.textOnAccent : BackroomsColor.textSecondary)
                .frame(maxWidth: .infinity)
                .frame(height: height)
                .background(isSelected ? BackroomsColor.bgAccent : BackroomsColor.bgSurface)
                .overlay(
                    RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                        .stroke(
                            isSelected ? BackroomsColor.borderStrong : BackroomsColor.borderDefault,
                            lineWidth: isSelected ? BackroomsMetrics.strokeStrong : BackroomsMetrics.strokeThin
                        )
                )
                .clipShape(RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS))
                .shadow(color: isSelected ? BackroomsColor.bgAccent.opacity(0.35) : BackroomsColor.transparent, radius: 12)
        }
        .buttonStyle(.plain)
    }
}

// MARK: - VHS Segmented Meter & Animated Equalizer

struct VHSSegmentedMeter: View {
    let progress: Double // 0.0 ... 1.0
    var segments: Int = 14

    var body: some View {
        let filledCount = Int(round(max(0, min(1, progress)) * Double(segments)))
        HStack(spacing: BackroomsMetrics.spaceXS) {
            ForEach(0..<segments, id: \.self) { index in
                Rectangle()
                    .fill(index < filledCount ? BackroomsColor.bgAccent : BackroomsColor.bgSurface)
                    .overlay(
                        Rectangle().stroke(
                            index < filledCount ? BackroomsColor.bgAccent : BackroomsColor.borderDefault,
                            lineWidth: BackroomsMetrics.strokeThin
                        )
                    )
                    .frame(width: 13, height: 10)
            }
        }
    }
}

struct BackroomsVoiceEqualizer: View {
    private let baseHeights: [CGFloat] = [8, 16, 11, 18, 9]
    @State private var pulse = false

    var body: some View {
        HStack(spacing: 3) {
            ForEach(Array(baseHeights.enumerated()), id: \.offset) { idx, h in
                let animatedHeight = pulse
                    ? max(6, min(20, idx.isMultiple(of: 2) ? h + 4 : h - 4))
                    : h
                Rectangle()
                    .fill(BackroomsColor.bgAccent)
                    .frame(width: 3, height: animatedHeight)
            }
        }
        .onAppear {
            withAnimation(.easeInOut(duration: 0.35).repeatForever(autoreverses: true)) {
                pulse = true
            }
        }
    }
}

// MARK: - Form Inputs (Phone Row, Single-line Input, Multiline Editor, Surface Container)

struct BackroomsPhoneInputRow: View {
    static let countryCodes: [String] = ["+49", "+1", "+44", "+33", "+90", "+31"]

    @Binding var countryCode: String
    @Binding var phoneNumber: String

    var body: some View {
        HStack(spacing: BackroomsMetrics.space10) {
            Menu {
                ForEach(Self.countryCodes, id: \.self) { code in
                    Button(code) { countryCode = code }
                }
            } label: {
                HStack(spacing: 6) {
                    Text(countryCode)
                        .font(BackroomsFont.labelBold)
                        .foregroundStyle(BackroomsColor.textPrimary)
                    Image(systemName: AppIcon.chevronDown.systemName)
                        .font(.system(size: 11, weight: .semibold))
                        .foregroundStyle(BackroomsColor.textSecondary)
                }
                .frame(width: 88, height: BackroomsMetrics.controlHeight)
                .background(BackroomsColor.bgSurface)
                .overlay(
                    RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                        .stroke(BackroomsColor.borderDefault, lineWidth: BackroomsMetrics.strokeThin)
                )
            }

            TextField(
                "",
                text: $phoneNumber,
                prompt: Text("170 123 4567").foregroundStyle(BackroomsColor.textMuted)
            )
            .keyboardType(.phonePad)
            .textContentType(.telephoneNumber)
            .font(BackroomsFont.labelBold)
            .foregroundStyle(BackroomsColor.textPrimary)
            .tint(BackroomsColor.bgAccent)
            .padding(.horizontal, BackroomsMetrics.spaceLG)
            .frame(height: BackroomsMetrics.controlHeight)
            .background(BackroomsColor.bgSurface)
            .overlay(
                RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                    .stroke(BackroomsColor.borderStrong, lineWidth: BackroomsMetrics.strokeStrong)
            )
        }
    }
}

struct BackroomsTextInputField: View {
    let label: String
    let placeholder: String
    @Binding var text: String
    var isAccentLabel: Bool = true
    var isStrongBorder: Bool = true
    var keyboardType: UIKeyboardType = .default
    var helperText: String? = nil

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(label)
                .font(BackroomsFont.microTag)
                .tracking(BackroomsMetrics.trackingMicro)
                .foregroundStyle(isAccentLabel ? BackroomsColor.textAccent : BackroomsColor.textSecondary)

            TextField(
                "",
                text: $text,
                prompt: Text(placeholder).foregroundStyle(BackroomsColor.textMuted)
            )
            .keyboardType(keyboardType)
            .textInputAutocapitalization(keyboardType == .URL ? .never : .sentences)
            .autocorrectionDisabled(keyboardType == .URL)
            .font(BackroomsFont.labelBold)
            .foregroundStyle(BackroomsColor.textPrimary)
            .tint(BackroomsColor.bgAccent)
            .padding(.horizontal, BackroomsMetrics.space14)
            .frame(height: BackroomsMetrics.inputHeight)
            .background(BackroomsColor.bgSurface)
            .overlay(
                RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                    .stroke(
                        isStrongBorder ? BackroomsColor.borderStrong : BackroomsColor.borderDefault,
                        lineWidth: isStrongBorder ? BackroomsMetrics.strokeStrong : BackroomsMetrics.strokeThin
                    )
            )

            if let helperText {
                Text(helperText)
                    .font(BackroomsFont.body)
                    .foregroundStyle(BackroomsColor.textMuted)
            }
        }
    }
}

struct BackroomsMultilineEditor: View {
    let label: String
    let placeholder: String
    @Binding var text: String

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(label)
                .font(BackroomsFont.microTag)
                .tracking(BackroomsMetrics.trackingMicro)
                .foregroundStyle(BackroomsColor.textSecondary)

            ZStack(alignment: .topLeading) {
                if text.isEmpty {
                    Text(placeholder)
                        .font(BackroomsFont.body)
                        .foregroundStyle(BackroomsColor.textMuted)
                        .padding(.horizontal, BackroomsMetrics.space14)
                        .padding(.vertical, BackroomsMetrics.space14)
                        .allowsHitTesting(false)
                }

                TextEditor(text: $text)
                    .font(BackroomsFont.body)
                    .foregroundStyle(BackroomsColor.textPrimary)
                    .tint(BackroomsColor.bgAccent)
                    .scrollContentBackground(.hidden)
                    .padding(BackroomsMetrics.space10)
            }
            .frame(height: BackroomsMetrics.editorHeight)
            .background(BackroomsColor.bgSurface)
            .overlay(
                RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                    .stroke(BackroomsColor.borderDefault, lineWidth: BackroomsMetrics.strokeThin)
            )
        }
    }
}

struct BackroomsSurfaceCard<Content: View>: View {
    var highlighted: Bool = false
    @ViewBuilder let content: () -> Content

    var body: some View {
        VStack(alignment: .leading, spacing: BackroomsMetrics.spaceMD) {
            content()
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(BackroomsMetrics.spaceLG)
        .background(highlighted ? BackroomsColor.bgElevated : BackroomsColor.bgSurface)
        .overlay(
            RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                .stroke(
                    highlighted ? BackroomsColor.borderStrong : BackroomsColor.borderDefault,
                    lineWidth: highlighted ? BackroomsMetrics.strokeStrong : BackroomsMetrics.strokeThin
                )
        )
    }
}

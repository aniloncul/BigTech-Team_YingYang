import SwiftUI

// MARK: - Direction A (Liminal Dark) Design Tokens
// Mirrors Figma Variables: Backrooms / Theme A (Dark) & Backrooms / Layout

enum BackroomsColor {
    static let bgCanvas      = Color(hex: 0x0A0905) // color/bg/canvas
    static let bgSurface     = Color(hex: 0x14120A) // color/bg/surface
    static let bgElevated    = Color(hex: 0x1F1C10) // color/bg/elevated
    static let bgAccent      = Color(hex: 0xDFD158) // color/bg/accent (Fluorescent Yellow)
    static let bgDanger      = Color(hex: 0xD93626) // color/bg/danger (VHS REC Red)
    static let bgExit        = Color(hex: 0x43D17A) // color/bg/exit (EXIT Sign Green)

    static let textPrimary   = Color(hex: 0xFAF5C8) // color/text/primary
    static let textSecondary = Color(hex: 0xABA071) // color/text/secondary
    static let textMuted     = Color(hex: 0x736A47) // color/text/muted
    static let textOnAccent  = Color(hex: 0x0A0905) // color/text/on-accent
    static let textAccent    = Color(hex: 0xDFD158) // color/text/accent
    static let textRec       = Color(hex: 0xD93626) // color/text/rec
    static let textExit      = Color(hex: 0x43D17A) // color/text/exit

    static let borderDefault = Color(hex: 0x332E1B) // color/border/default
    static let borderStrong  = Color(hex: 0xDFD158) // color/border/strong
    static let borderRec     = Color(hex: 0xD93626) // color/border/rec

    static let corridorMid   = Color(hex: 0x8F8021)
    static let corridorDeep  = Color(hex: 0x524814)
    static let corridorLight = Color(hex: 0xC2B136)
}

enum BackroomsMetrics {
    static let spaceXS: CGFloat = 4
    static let spaceSM: CGFloat = 8
    static let spaceMD: CGFloat = 12
    static let spaceLG: CGFloat = 16
    static let spaceXL: CGFloat = 24

    static let radiusNone: CGFloat = 0
    static let radiusXS: CGFloat = 2
    static let radiusSM: CGFloat = 4

    static let strokeThin: CGFloat = 1
    static let strokeStrong: CGFloat = 1.5
}

// MARK: - Typography (Dynamic Type-aware VT323 + IBM Plex Mono)
// Bundle VT323-Regular.ttf & IBMPlexMono-{Regular,Medium,SemiBold,Bold}.ttf in Info.plist (UIAppFonts).
// Falls back cleanly to system monospaced if custom fonts are not yet bundled.

enum BackroomsFont {
    static func tapeHero(_ size: CGFloat = 80) -> Font {
        .custom("VT323-Regular", size: size, relativeTo: .largeTitle)
    }
    static let headingLG = Font.custom("VT323-Regular", size: 32, relativeTo: .title)
    static let headingMD = Font.custom("VT323-Regular", size: 24, relativeTo: .title3)
    static let hudStamp  = Font.custom("VT323-Regular", size: 18, relativeTo: .headline)

    static let labelBold   = Font.custom("IBMPlexMono-Bold", size: 14, relativeTo: .callout)
    static let labelMedium = Font.custom("IBMPlexMono-SemiBold", size: 13, relativeTo: .subheadline)
    static let body        = Font.custom("IBMPlexMono-Regular", size: 12, relativeTo: .footnote)
    static let microTag    = Font.custom("IBMPlexMono-SemiBold", size: 10, relativeTo: .caption2)
}

// MARK: - Hex Color Helper

extension Color {
    init(hex: UInt32, opacity: Double = 1.0) {
        let r = Double((hex >> 16) & 0xFF) / 255.0
        let g = Double((hex >> 8) & 0xFF) / 255.0
        let b = Double(hex & 0xFF) / 255.0
        self.init(.sRGB, red: r, green: g, blue: b, opacity: opacity)
    }
}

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
                // 48pt orthogonal acoustic ceiling grid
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

                // Subtle CRT scanlines every 10pt
                var scanPath = Path()
                var sy: CGFloat = 4
                while sy < size.height {
                    scanPath.move(to: CGPoint(x: 0, y: sy))
                    scanPath.addLine(to: CGPoint(x: size.width, y: sy))
                    sy += 10
                }
                context.stroke(scanPath, with: .color(Color.black.opacity(0.22)), lineWidth: 1)
            }
            .ignoresSafeArea()
            .allowsHitTesting(false)

            // Top buzzing fluorescent lamp wash
            LinearGradient(
                colors: [BackroomsColor.bgAccent.opacity(0.13), .clear],
                startPoint: .top,
                endPoint: .bottom
            )
            .frame(height: 150)
            .ignoresSafeArea(edges: .top)
            .allowsHitTesting(false)
        }
    }
}

// MARK: - Concept 01 Logo: Infinite Corridor (Pure SwiftUI Vector)

struct InfiniteCorridorLogo: View {
    var size: CGFloat = 34

    var body: some View {
        Canvas { ctx, canvasSize in
            let s = min(canvasSize.width, canvasSize.height) / 64.0
            func pt(_ x: CGFloat, _ y: CGFloat) -> CGPoint { CGPoint(x: x * s, y: y * s) }
            func rect(_ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ h: CGFloat) -> CGRect {
                CGRect(x: x * s, y: y * s, width: w * s, height: h * s)
            }

            // Outer frame
            ctx.fill(Path(rect(2, 2, 60, 60)), with: .color(BackroomsColor.bgCanvas))
            ctx.stroke(Path(rect(2, 2, 60, 60)), with: .color(BackroomsColor.bgAccent), lineWidth: max(1.2, 2 * s))

            // 1-point perspective diagonals
            var diag = Path()
            diag.move(to: pt(2, 2));   diag.addLine(to: pt(23, 20))
            diag.move(to: pt(62, 2));  diag.addLine(to: pt(41, 20))
            diag.move(to: pt(2, 62));  diag.addLine(to: pt(23, 52))
            diag.move(to: pt(62, 62)); diag.addLine(to: pt(41, 52))
            ctx.stroke(diag, with: .color(BackroomsColor.corridorDeep), lineWidth: max(0.8, 1.2 * s))

            // Nested receding doorways
            ctx.stroke(Path(rect(9, 8, 46, 50)), with: .color(BackroomsColor.corridorMid), lineWidth: max(1, 1.5 * s))
            ctx.stroke(Path(rect(16, 14, 32, 40)), with: .color(BackroomsColor.corridorLight), lineWidth: max(1, 1.5 * s))

            // Lit distant doorway + inner dark void
            ctx.fill(Path(rect(23, 20, 18, 32)), with: .color(BackroomsColor.bgAccent))
            ctx.fill(Path(rect(27, 25, 10, 27)), with: .color(BackroomsColor.bgCanvas))

            // Overhead fluorescent ceiling slit
            ctx.fill(Path(rect(26, 10, 12, 2.5)), with: .color(BackroomsColor.textPrimary))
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

// MARK: - Reusable Found-Footage Chrome & Controls

struct FootageHUDBar: View {
    var cameraLabel: String = "CAM_00"
    @State private var blink = true

    var body: some View {
        HStack {
            HStack(spacing: 6) {
                Circle()
                    .fill(BackroomsColor.bgDanger)
                    .frame(width: 8, height: 8)
                    .opacity(blink ? 1.0 : 0.25)
                    .recGlow()
                Text("REC  \(cameraLabel)")
                    .font(BackroomsFont.hudStamp)
                    .foregroundStyle(BackroomsColor.textRec)
            }
            Spacer()
            Text("SP  \(Self.timeString)")
                .font(BackroomsFont.hudStamp)
                .foregroundStyle(BackroomsColor.textSecondary)
        }
        .padding(.horizontal, 20)
        .padding(.vertical, 8)
        .onAppear {
            withAnimation(.easeInOut(duration: 0.9).repeatForever(autoreverses: true)) {
                blink.toggle()
            }
        }
    }

    private static var timeString: String {
        let formatter = DateFormatter()
        formatter.dateFormat = "HH:mm"
        return formatter.string(from: Date())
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
                .tracking(0.8)
                .foregroundStyle(BackroomsColor.textPrimary)
            Spacer()
            Text(rightText)
                .font(BackroomsFont.microTag)
                .tracking(0.8)
                .foregroundStyle(rightColor)
        }
        .padding(.horizontal, 10)
        .padding(.vertical, 8)
        .background(BackroomsColor.bgElevated)
        .overlay(Rectangle().stroke(BackroomsColor.borderDefault, lineWidth: BackroomsMetrics.strokeThin))
    }
}

struct BackroomsPrimaryButtonStyle: ButtonStyle {
    @Environment(\.isEnabled) private var isEnabled

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(BackroomsFont.labelBold)
            .foregroundStyle(isEnabled ? BackroomsColor.textOnAccent : BackroomsColor.textMuted)
            .frame(maxWidth: .infinity)
            .frame(height: 52)
            .background(isEnabled ? BackroomsColor.bgAccent : BackroomsColor.bgElevated)
            .overlay(
                RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                    .stroke(isEnabled ? BackroomsColor.borderStrong : BackroomsColor.borderDefault, lineWidth: BackroomsMetrics.strokeStrong)
            )
            .clipShape(RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS))
            .opacity(configuration.isPressed ? 0.85 : 1.0)
            .shadow(color: isEnabled ? BackroomsColor.bgAccent.opacity(0.35) : .clear, radius: 14)
    }
}

struct BackroomsAbortButtonStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(BackroomsFont.labelBold)
            .foregroundStyle(BackroomsColor.textRec)
            .frame(maxWidth: .infinity)
            .frame(height: 52)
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
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            Image(systemName: systemImage)
                .font(.system(size: 16, weight: .semibold))
                .foregroundStyle(BackroomsColor.textPrimary)
                .frame(width: 40, height: 40)
                .background(BackroomsColor.bgSurface)
                .overlay(
                    RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                        .stroke(BackroomsColor.borderDefault, lineWidth: BackroomsMetrics.strokeThin)
                )
        }
    }
}

struct BackroomsChip: View {
    let label: String
    let isSelected: Bool
    var height: CGFloat = 42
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
                        .stroke(isSelected ? BackroomsColor.borderStrong : BackroomsColor.borderDefault, lineWidth: isSelected ? BackroomsMetrics.strokeStrong : BackroomsMetrics.strokeThin)
                )
                .clipShape(RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS))
                .shadow(color: isSelected ? BackroomsColor.bgAccent.opacity(0.35) : .clear, radius: 12)
        }
    }
}

struct VHSSegmentedMeter: View {
    let progress: Double // 0.0 ... 1.0
    var segments: Int = 14

    var body: some View {
        let filledCount = Int(round(max(0, min(1, progress)) * Double(segments)))
        HStack(spacing: 4) {
            ForEach(0..<segments, id: \.self) { index in
                Rectangle()
                    .fill(index < filledCount ? BackroomsColor.bgAccent : BackroomsColor.bgSurface)
                    .overlay(
                        Rectangle().stroke(
                            index < filledCount ? BackroomsColor.bgAccent : BackroomsColor.borderDefault,
                            lineWidth: 1
                        )
                    )
                    .frame(width: 13, height: 10)
            }
        }
    }
}

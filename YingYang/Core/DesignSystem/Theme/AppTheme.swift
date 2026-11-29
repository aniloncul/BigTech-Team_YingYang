import SwiftUI

nonisolated enum ThemeIdentifier: String, CaseIterable, Codable, Sendable, Identifiable {
    case backroomsLiminalDark = "backrooms_liminal_dark"
    case obsidianStealth = "obsidian_stealth"
    case nordicDaylight = "nordic_daylight"

    var id: String { rawValue }
}

nonisolated struct AppBrand: Sendable {
    let workingName: String
    let tagline: String
    let supportRegionLabel: String

    static let current = AppBrand(
        workingName: "BACKROOMS",
        tagline: "SOCIAL EXIT SYSTEM // LVL 00",
        supportRegionLabel: "LVL 00 · EU-PINNED"
    )
}

// MARK: - Direction A (Liminal Dark) Semantic Design Tokens
// Mirrors Figma Variables: Backrooms / Theme A (Dark) & Backrooms / Layout

nonisolated enum BackroomsColor: Sendable {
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

    static let transparent   = Color.clear
    static let scanlineDark  = Color.black.opacity(0.22)
}

nonisolated enum BackroomsMetrics: Sendable {
    static let spaceXXS: CGFloat = 2
    static let spaceXS: CGFloat = 4
    static let spaceSM: CGFloat = 8
    static let space10: CGFloat = 10
    static let spaceMD: CGFloat = 12
    static let space14: CGFloat = 14
    static let spaceLG: CGFloat = 16
    static let space18: CGFloat = 18
    static let space20: CGFloat = 20
    static let space22: CGFloat = 22
    static let spaceXL: CGFloat = 24
    static let space26: CGFloat = 26
    static let space28: CGFloat = 28

    static let radiusNone: CGFloat = 0
    static let radiusXS: CGFloat = 2
    static let radiusSM: CGFloat = 4

    static let strokeThin: CGFloat = 1
    static let strokeStrong: CGFloat = 1.5
    static let strokeViewfinder: CGFloat = 1.8
    static let strokeSheetTop: CGFloat = 2

    static let controlHeight: CGFloat = 52
    static let inputHeight: CGFloat = 46
    static let chipHeight: CGFloat = 42
    static let delayChipHeight: CGFloat = 48
    static let iconButtonSize: CGFloat = 40
    static let voiceCardWidth: CGFloat = 144
    static let voiceCardHeight: CGFloat = 100
    static let editorHeight: CGFloat = 96

    static let trackingMicro: CGFloat = 0.8
    static let trackingTight: CGFloat = 0.6
    static let trackingHUD: CGFloat = 1.0
    static let trackingHeading: CGFloat = 0.5
}

nonisolated enum BackroomsFont: Sendable {
    static func tapeHero(_ size: CGFloat = 80) -> Font {
        .custom("VT323-Regular", size: size, relativeTo: .largeTitle)
    }

    static let logoWordmark  = Font.custom("VT323-Regular", size: 38, relativeTo: .largeTitle)
    static let headingLG     = Font.custom("VT323-Regular", size: 32, relativeTo: .title)
    static let sheetHeading  = Font.custom("VT323-Regular", size: 28, relativeTo: .title2)
    static let headingMD     = Font.custom("VT323-Regular", size: 24, relativeTo: .title3)
    static let hudStamp      = Font.custom("VT323-Regular", size: 18, relativeTo: .headline)

    static let labelBold     = Font.custom("IBMPlexMono-Bold", size: 14, relativeTo: .callout)
    static let labelMedium   = Font.custom("IBMPlexMono-SemiBold", size: 13, relativeTo: .subheadline)
    static let bodyMedium    = Font.custom("IBMPlexMono-Medium", size: 12, relativeTo: .footnote)
    static let body          = Font.custom("IBMPlexMono-Regular", size: 12, relativeTo: .footnote)
    static let microTag      = Font.custom("IBMPlexMono-SemiBold", size: 10, relativeTo: .caption2)
    static let iconCompact   = Font.custom("IBMPlexMono-Bold", size: 11, relativeTo: .caption)
    static let iconRegular   = Font.custom("IBMPlexMono-SemiBold", size: 16, relativeTo: .body)
}

nonisolated extension Color {
    init(hex: UInt32, opacity: Double = 1.0) {
        let r = Double((hex >> 16) & 0xFF) / 255.0
        let g = Double((hex >> 8) & 0xFF) / 255.0
        let b = Double(hex & 0xFF) / 255.0
        self.init(.sRGB, red: r, green: g, blue: b, opacity: opacity)
    }
}

nonisolated struct DesignColors: Sendable {
    let bgPrimary: Color
    let bgSecondary: Color
    let surfaceElevated: Color
    let surfaceSubtle: Color
    let borderSubtle: Color
    let textPrimary: Color
    let textSecondary: Color
    let textOnAccent: Color
    let actionPrimary: Color
    let actionPrimaryPressed: Color
    let actionSecondary: Color
    let accentInfo: Color
    let statusSuccess: Color
    let statusWarning: Color
    let statusDanger: Color
    let statusActive: Color
}

nonisolated struct DesignTypography: Sendable {
    let heroTitle: Font
    let screenTitle: Font
    let sectionTitle: Font
    let cardTitle: Font
    let body: Font
    let bodyEmphasis: Font
    let caption: Font
    let monoMetric: Font

    static let standard = DesignTypography(
        heroTitle: .largeTitle.weight(.bold),
        screenTitle: .title2.weight(.bold),
        sectionTitle: .headline.weight(.semibold),
        cardTitle: .subheadline.weight(.semibold),
        body: .body,
        bodyEmphasis: .body.weight(.semibold),
        caption: .caption.weight(.medium),
        monoMetric: .system(.footnote, design: .monospaced).weight(.semibold)
    )

    static let backrooms = DesignTypography(
        heroTitle: BackroomsFont.tapeHero(40),
        screenTitle: BackroomsFont.headingLG,
        sectionTitle: BackroomsFont.headingMD,
        cardTitle: BackroomsFont.labelBold,
        body: BackroomsFont.body,
        bodyEmphasis: BackroomsFont.labelMedium,
        caption: BackroomsFont.microTag,
        monoMetric: BackroomsFont.hudStamp
    )
}

nonisolated struct DesignSpacing: Sendable {
    let xxs: CGFloat
    let xs: CGFloat
    let sm: CGFloat
    let md: CGFloat
    let lg: CGFloat
    let xl: CGFloat
    let xxl: CGFloat
}

nonisolated struct DesignRadii: Sendable {
    let sm: CGFloat
    let md: CGFloat
    let lg: CGFloat
    let pill: CGFloat
}

nonisolated struct DesignShadows: Sendable {
    let cardColor: Color
    let cardRadius: CGFloat
    let cardY: CGFloat
}

nonisolated struct DesignMotion: Sendable {
    let fastDuration: Double
    let standardDuration: Double
    let emphasisDuration: Double
}

nonisolated enum AppIcon: String, CaseIterable, Sendable {
    case rescue = "phone.arrow.up.right.fill"
    case activeCall = "waveform.path.ecg"
    case personas = "person.2.fill"
    case history = "clock.arrow.circlepath"
    case settings = "gearshape"
    case shield = "lock.shield.fill"
    case language = "globe.europe.africa.fill"
    case phone = "iphone.gen3"
    case timer = "timer"
    case check = "checkmark.circle.fill"
    case warning = "exclamationmark.triangle.fill"
    case close = "xmark"
    case chevronRight = "chevron.right"
    case chevronLeft = "chevron.left"
    case chevronDown = "chevron.down"
    case sparkle = "sparkles"
    case speed = "gauge.with.dots.needle.67percent"
    case trash = "trash"
    case palette = "paintpalette.fill"
    case play = "play.fill"
    case stop = "stop.fill"
    case pencil = "pencil"
    case plus = "plus"
    case server = "server.rack"

    var systemName: String { rawValue }
}

nonisolated protocol AppTheme: Sendable {
    var id: ThemeIdentifier { get }
    var displayName: String { get }
    var isDark: Bool { get }
    var colors: DesignColors { get }
    var typography: DesignTypography { get }
    var spacing: DesignSpacing { get }
    var radii: DesignRadii { get }
    var shadows: DesignShadows { get }
    var motion: DesignMotion { get }
}

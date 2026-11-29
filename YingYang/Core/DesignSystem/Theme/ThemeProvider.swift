import Observation
import SwiftUI

@Observable
final class ThemeProvider {
    private static let storageKey = "backrooms.selected_theme"

    var currentThemeID: ThemeIdentifier {
        didSet {
            UserDefaults.standard.set(currentThemeID.rawValue, forKey: Self.storageKey)
        }
    }

    init(defaultTheme: ThemeIdentifier? = nil) {
        if let defaultTheme {
            self.currentThemeID = defaultTheme
        } else if let saved = UserDefaults.standard.string(forKey: Self.storageKey),
                  let parsed = ThemeIdentifier(rawValue: saved) {
            self.currentThemeID = parsed
        } else {
            self.currentThemeID = .backroomsLiminalDark
        }
    }

    var currentTheme: any AppTheme {
        switch currentThemeID {
        case .backroomsLiminalDark:
            BackroomsLiminalDarkTheme()
        case .obsidianStealth:
            ObsidianStealthTheme()
        case .nordicDaylight:
            NordicDaylightTheme()
        }
    }

    var preferredColorScheme: ColorScheme {
        currentTheme.isDark ? .dark : .light
    }

    func setTheme(_ id: ThemeIdentifier) {
        withAnimation(.easeInOut(duration: currentTheme.motion.standardDuration)) {
            currentThemeID = id
        }
    }
}

private nonisolated struct AppThemeEnvironmentKey: EnvironmentKey {
    static let defaultValue: any AppTheme = BackroomsLiminalDarkTheme()
}

extension EnvironmentValues {
    var theme: any AppTheme {
        get { self[AppThemeEnvironmentKey.self] }
        set { self[AppThemeEnvironmentKey.self] = newValue }
    }
}

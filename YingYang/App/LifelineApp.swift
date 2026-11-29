import SwiftData
import SwiftUI

@main
struct LifelineApp: App {
    @State private var themeProvider = ThemeProvider()
    @State private var container: AppContainer
    @State private var router: AppRouter

    init() {
        let appContainer = AppContainer()
        _container = State(initialValue: appContainer)
        _router = State(initialValue: AppRouter(container: appContainer))
    }

    var body: some Scene {
        WindowGroup {
            AppRouterView(
                container: container,
                themeProvider: themeProvider,
                router: router
            )
            .environment(\.theme, themeProvider.currentTheme)
            .preferredColorScheme(themeProvider.preferredColorScheme)
        }
        .modelContainer(container.modelContainer)
    }
}

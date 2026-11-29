# BACKROOMS — SwiftUI Partner Handoff Kit (Direction A · Liminal Dark)

Drop-in iOS 17+ SwiftUI files implementing the locked **Direction A (Liminal Dark)** Design System, **Logo 01 (Infinite Corridor)**, and all **6 screens** from Figma.

---

## 1. Ready-to-AirDrop Source Files

All files are generated and reviewed for iOS 17+ / Swift 6 concurrency (ready to compile in Xcode on your partner's Mac):
* [BackroomsTheme.swift](file:///Users/nazlidenizerdogan/.gemini/antigravity/scratch/BackroomsSwiftUI/BackroomsTheme.swift) — Exact Figma color tokens, Dynamic-Type `VT323` + `IBM Plex Mono` fonts, VHS phosphor/REC glows, `BackroomsBackground` (48pt dropped-ceiling grid + scanlines + fluorescent wash), pure SwiftUI `InfiniteCorridorLogo`, `ViewfinderBrackets`, `VHSSegmentedMeter`, `FootageHUDBar`, and sharp button/chip styles.
* [BackroomsModels.swift](file:///Users/nazlidenizerdogan/.gemini/antigravity/scratch/BackroomsSwiftUI/BackroomsModels.swift) — `@Observable BackroomsStore`, type-safe enums (`CallerGender`, `CallerAge`, `VoiceUrgency`, `CallDelay` with **`10S`** stage demo preset), `Persona`, `ScheduledExitCall`, and `BackroomsBackendProtocol` ready for Vonage + Voice Preview.
* [BackroomsScreens.swift](file:///Users/nazlidenizerdogan/.gemini/antigravity/scratch/BackroomsSwiftUI/BackroomsScreens.swift) — All **6 screens** (`PhoneSetupView`, `PersonaLibraryView`, `CallerEditorView`, `ScheduleCallSheet`, `ActiveCountdownView`, `SettingsView`) wired end-to-end inside `BackroomsRootView`.
* [InfiniteCorridorLogo.svg](file:///Users/nazlidenizerdogan/.gemini/antigravity/scratch/BackroomsSwiftUI/InfiniteCorridorLogo.svg) — Raw vector SVG for Xcode `Assets.xcassets` / iOS App Icon.

---

## 2. 3-Step Xcode Integration (5 Minutes)

### Step A — Drop the 3 `.swift` files into Xcode
Set your app entry point (`@main App`) to render `BackroomsRootView()`:
```swift
@main
struct BackroomsApp: App {
    var body: some Scene {
        WindowGroup {
            BackroomsRootView()
        }
    }
}
```

### Step B — Bundle the 2 Free Google Fonts (`VT323` + `IBM Plex Mono`)
Download `VT323` and `IBM Plex Mono` from Google Fonts, add these `.ttf` files to your Xcode target, and register them in `Info.plist` under **`Fonts provided by application` (`UIAppFonts`)**:
* `VT323-Regular.ttf`
* `IBMPlexMono-Regular.ttf`
* `IBMPlexMono-Medium.ttf`
* `IBMPlexMono-SemiBold.ttf`
* `IBMPlexMono-Bold.ttf`

> [!TIP]
> Double-check PostScript font names match `VT323-Regular`, `IBMPlexMono-Regular`, `IBMPlexMono-SemiBold`, and `IBMPlexMono-Bold` (all mapped inside `BackroomsFont` in [BackroomsTheme.swift](file:///Users/nazlidenizerdogan/.gemini/antigravity/scratch/BackroomsSwiftUI/BackroomsTheme.swift)).

### Step C — Plug Vonage + Voice Preview into `BackroomsBackendProtocol`
Replace `MockBackroomsBackend` in [BackroomsModels.swift](file:///Users/nazlidenizerdogan/.gemini/antigravity/scratch/BackroomsSwiftUI/BackroomsModels.swift) with your real implementation of these 4 methods:

| Method | Payload / Behavior |
| :--- | :--- |
| `scheduleCall(persona:delaySeconds:targetPhone:)` | Trigger backend timer (`delaySeconds` — supports `10` for stage demo) to place a real Vonage outbound AI voice call using `persona.name`, `gender`, `age`, `voice`, `motivation`, and `targetPhone`. Return a `callId`. |
| `cancelCall(callId:)` | Abort the pending scheduled call before it rings. Called when user taps **`ABORT EXIT CALL`** on Screen 05. |
| `playVoicePreview(voice:gender:age:)` | Play a 2-second urgent/rushed/panicked voice sample via `AVAudioPlayer` on Screen 03. |
| `stopVoicePreview()` | Stop audio playback immediately when tapping Stop, switching cards, or dismissing Screen 03. |

---

## 3. Quick Token Reference (Figma → SwiftUI)

| Figma Variable | Hex | SwiftUI Token | Usage |
| :--- | :--- | :--- | :--- |
| `color/bg/canvas` | `#0A0905` | `BackroomsColor.bgCanvas` | Screen background / doorway void |
| `color/bg/surface` | `#14120A` | `BackroomsColor.bgSurface` | Cards, inputs, bottom sheet |
| `color/bg/elevated` | `#1F1C10` | `BackroomsColor.bgElevated` | HUD strips, active voice card, disabled CTA |
| `color/bg/accent` | `#DFD158` | `BackroomsColor.bgAccent` | Primary CTA, active chips, `00:10` timer |
| `color/text/primary` | `#FAF5C8` | `BackroomsColor.textPrimary` | Headings, caller names, input values |
| `color/text/secondary` | `#ABA071` | `BackroomsColor.textSecondary` | Excuse previews, descriptions |
| `color/text/muted` | `#736A47` | `BackroomsColor.textMuted` | Helper hints, disabled text |
| `color/bg/danger` | `#D93626` | `BackroomsColor.bgDanger` | Blinking `REC` dot, `ABORT EXIT CALL` |
| `color/bg/exit` | `#43D17A` | `BackroomsColor.bgExit` | `EXIT SIGNAL ARMED`, `10S` stage cue |
| `color/border/default` | `#332E1B` | `BackroomsColor.borderDefault` | Idle card & input borders (`1pt`) |
| `color/border/strong` | `#DFD158` | `BackroomsColor.borderStrong` | Focused inputs, active states (`1.5pt`) |

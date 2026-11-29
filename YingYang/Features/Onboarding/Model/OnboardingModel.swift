import Foundation

struct OnboardingStep: Identifiable, Equatable {
    let id: Int
    let badge: String
    let icon: AppIcon
    let title: String
    let subtitle: String
    let highlights: [String]

    static let defaultSteps: [OnboardingStep] = [
        OnboardingStep(
            id: 0,
            badge: "Step 1 of 3 · Instant PSTN",
            icon: .rescue,
            title: "The call that saves your night.",
            subtitle: "Receive a real incoming phone call to your German (+49) mobile number within seconds.",
            highlights: [
                "One-tap Escape Call from a stalled meeting, awkward date, or hallway chat",
                "Natural barge-in voice AI — interrupt anytime just like a real caller",
                "Zero third-party call spoofing: calls only your own verified number"
            ]
        ),
        OnboardingStep(
            id: 1,
            badge: "Step 2 of 3 · Tavily Grounding",
            icon: .sparkle,
            title: "Hyper-credible local alibis.",
            subtitle: "While your phone rings, Lifeline fetches real German transit and weather context.",
            highlights: [
                "Ringing-Window Grounding runs in parallel with 0 ms hot-path latency",
                "Gradium EU 5-language voice agent: English, German, French, Portuguese, Spanish",
                "Sub-550 ms voice-to-voice turnaround via Frankfurt EU nodes"
            ]
        ),
        OnboardingStep(
            id: 2,
            badge: "Step 3 of 3 · EU Privacy",
            icon: .shield,
            title: "GDPR-first by design.",
            subtitle: "Your voice pipeline and telemetry stay EU-pinned with full data control.",
            highlights: [
                "Transcripts are only stored when you explicitly opt in",
                "Stage latency telemetry helps keep calls responsive",
                "Delete your account and all call data anytime in Settings"
            ]
        )
    ]
}

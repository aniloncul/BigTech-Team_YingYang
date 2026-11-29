import AVFoundation
import Foundation

@MainActor
final class VoicePreviewAudioService: NSObject, AVAudioPlayerDelegate, AVSpeechSynthesizerDelegate {
    private var audioPlayer: AVAudioPlayer?
    private let synthesizer = AVSpeechSynthesizer()
    private var playbackContinuation: CheckedContinuation<Void, Never>?

    override init() {
        super.init()
        synthesizer.delegate = self
    }

    func playAudioData(_ data: Data) async {
        stop()
        configureAudioSession()
        do {
            let player = try AVAudioPlayer(data: data)
            player.delegate = self
            player.prepareToPlay()
            audioPlayer = player
            await withCheckedContinuation { continuation in
                playbackContinuation = continuation
                if !player.play() {
                    resumePlaybackIfNeeded()
                }
            }
        } catch {
            resumePlaybackIfNeeded()
        }
    }

    func playSimulatedSpeech(
        voice: VoiceUrgency,
        gender: CallerGender,
        age: CallerAge,
        languageCode: String = "en"
    ) async {
        stop()
        configureAudioSession()

        let utterance = AVSpeechUtterance(string: voice.previewLine)
        utterance.voice = selectSystemVoice(languageCode: languageCode, gender: gender)

        let baseRate: Float
        let emotionPitchOffset: Float
        switch voice {
        case .frantic:
            baseRate = 0.57
            emotionPitchOffset = 0.08
        case .panicked:
            baseRate = 0.55
            emotionPitchOffset = 0.06
        case .rushed:
            baseRate = 0.54
            emotionPitchOffset = 0.02
        case .urgent:
            baseRate = 0.51
            emotionPitchOffset = -0.04
        case .worried:
            baseRate = 0.47
            emotionPitchOffset = -0.02
        }

        let genderPitchBase: Float
        switch gender {
        case .female: genderPitchBase = 1.08
        case .male: genderPitchBase = 0.88
        case .neutral: genderPitchBase = 0.99
        }

        let ageRateOffset: Float
        let agePitchOffset: Float
        switch age {
        case .twenties:
            ageRateOffset = 0.03
            agePitchOffset = 0.06
        case .thirties:
            ageRateOffset = 0.0
            agePitchOffset = 0.0
        case .forties:
            ageRateOffset = -0.02
            agePitchOffset = -0.06
        case .fiftiesUp:
            ageRateOffset = -0.05
            agePitchOffset = -0.11
        }

        utterance.rate = min(max(baseRate + ageRateOffset, 0.40), 0.62)
        utterance.pitchMultiplier = min(max(genderPitchBase + agePitchOffset + emotionPitchOffset, 0.72), 1.35)

        await withCheckedContinuation { continuation in
            playbackContinuation = continuation
            synthesizer.speak(utterance)
        }
    }

    private func selectSystemVoice(languageCode: String, gender: CallerGender) -> AVSpeechSynthesisVoice? {
        let localePrefix: String
        let defaultLocale: String
        switch languageCode.lowercased() {
        case "de":
            localePrefix = "de"
            defaultLocale = "de-DE"
        case "fr":
            localePrefix = "fr"
            defaultLocale = "fr-FR"
        case "es":
            localePrefix = "es"
            defaultLocale = "es-ES"
        case "pt":
            localePrefix = "pt"
            defaultLocale = "pt-BR"
        default:
            localePrefix = "en"
            defaultLocale = "en-US"
        }

        let matchingLang = AVSpeechSynthesisVoice.speechVoices().filter {
            $0.language.lowercased().hasPrefix(localePrefix)
        }
        let targetGender: AVSpeechSynthesisVoiceGender?
        switch gender {
        case .male: targetGender = .male
        case .female: targetGender = .female
        case .neutral: targetGender = .unspecified
        }

        let genderCandidates = matchingLang.filter { voice in
            guard let targetGender else { return true }
            return voice.gender == targetGender
        }
        let pool = genderCandidates.isEmpty ? matchingLang : genderCandidates
        if let best = pool.max(by: { lhs, rhs in
            lhs.quality.rawValue < rhs.quality.rawValue
        }) {
            return best
        }
        return AVSpeechSynthesisVoice(language: defaultLocale)
    }

    func stop() {
        if let player = audioPlayer {
            player.delegate = nil
            player.stop()
            audioPlayer = nil
        }
        if synthesizer.isSpeaking {
            synthesizer.stopSpeaking(at: .immediate)
        }
        resumePlaybackIfNeeded()
    }

    private func configureAudioSession() {
        #if os(iOS)
        let session = AVAudioSession.sharedInstance()
        try? session.setCategory(.playback, mode: .spokenAudio, options: [.duckOthers])
        try? session.setActive(true)
        #endif
    }

    private func resumePlaybackIfNeeded() {
        if let continuation = playbackContinuation {
            playbackContinuation = nil
            continuation.resume()
        }
    }

    nonisolated func audioPlayerDidFinishPlaying(_ player: AVAudioPlayer, successfully flag: Bool) {
        Task { @MainActor in
            self.audioPlayer = nil
            self.resumePlaybackIfNeeded()
        }
    }

    nonisolated func audioPlayerDecodeErrorDidOccur(_ player: AVAudioPlayer, error: (any Error)?) {
        Task { @MainActor in
            self.audioPlayer = nil
            self.resumePlaybackIfNeeded()
        }
    }

    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance) {
        Task { @MainActor in
            self.resumePlaybackIfNeeded()
        }
    }

    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didCancel utterance: AVSpeechUtterance) {
        Task { @MainActor in
            self.resumePlaybackIfNeeded()
        }
    }
}

# BACKROOMS — 2-Minute Product Demo Script & Audio Sheet

- **Output Video:** `demo_video/BACKROOMS_Product_Demo_2min.mp4` (`1920×1080`, `30 fps`, `H.264`, `01:58.36`)
- **Audio:** `48 kHz` Stereo AAC (`256 kbps`) — **100% voiceover & live caller demos generated via Gradium EU TTS (`gradium-tts-beta-202611`)**
- **Voices Used (from `backend/app/voice/voice_profile.py`):**
  - **Narrator:** `d9XCyhjo4JhkHF1d` (*Miles* — Young Adult `en-us`, decisive pitch cadence)
  - **Chloe (Panicked / Relieved):** `zizlEK8ZWwIygjJN` (*Kinsley* — Young Adult `en-us`, high forward urgency)
  - **Caller (Human User Mic):** `yk2FCQroF3f6O5Zg` (*Harvey* — `en-gb`, distinct conversational voice)

---

## Timeline & Script

| Act | Timecode | Role | Spoken Line |
| :---: | :---: | :--- | :--- |
| **1** | `00:01.00 – 00:06.42` | Narrator | Everyone has been trapped in an awkward date or an endless meeting where politely escaping feels impossible. |
| **1** | `00:06.63 – 00:12.10` | Narrator | Fake-call apps fail the second you speak — fake overlays, static recordings, and generic excuses. |
| **1** | `00:12.31 – 00:19.25` | Narrator | Meet Backrooms by Team Ying Yang: a native SwiftUI and real-time AI voice agent that places a real phone call to rescue your night. |
| **2** | `00:19.59 – 00:27.66` | Narrator | In the Caller Studio, craft any persona across five languages and over one hundred eighty Gradium voices, tuned by gender, age, and urgency. |
| **2** | `00:27.89 – 00:35.97` | Narrator | Tap Generate Motivation: Tavily scans today's live city news and transit alerts, while Gemini weaves the real headline into a believable excuse. |
| **2** | `00:36.16 – 00:39.72` | Narrator | Tap any emotion card for an instant forty-eight kilohertz Gradium preview. |
| **2** | `00:39.87 – 00:46.16` | **Chloe (48 kHz HD)** | *Hey, please tell me you can leave right now! The S-Bahn is completely down and I locked myself out in the rain!* |
| **3** | `00:46.49 – 00:53.79` | Narrator | Pick a timer — or our ten-second stage preset — and sync native Caller ID so your iPhone displays the exact persona name on the lock screen. |
| **3** | `00:54.00 – 01:02.34` | Narrator | During the countdown, our Warm Path runs Tavily grounding, drafts the opening with Gemini, and pre-synthesizes Gradium audio for a zero-millisecond greeting. |
| **4** | `01:02.61 – 01:06.81` | Narrator | Vonage places a real carrier call. Pick up, and Chloe speaks instantly. |
| **4** | `01:07.68 – 01:12.47` | **Chloe (PSTN)** | *Oh thank god you answered! I'm freezing outside the building and my phone is about to die!* |
| **4** | `01:12.59 – 01:15.02` | **User (Mic)** | *Whoa, wait — are you still stuck by the front door?* |
| **4** | `01:15.27 – 01:20.30` | **Chloe (PSTN — Clipped)** | *Yeah right under the awning, and because the S-Bahn near Alexanderplatz stopped running I can't even get to—* `[BARGE-IN CLEAR]` |
| **4** | `01:20.16 – 01:23.47` | **User (Barge-In)** | *Hey, don't worry — I'm grabbing my coat and heading out right now!* |
| **4** | `01:23.69 – 01:27.28` | **Chloe (Adapted)** | *Seriously? You're a lifesaver — just hurry, I'll wait right here!* |
| **4** | `01:27.61 – 01:38.14` | Narrator | Two-stage Speculative VAD overlaps Gemini streaming with pre-warmed Gradium TTS, while Vonage barge-in clears audio in sixty-four milliseconds and clips transcripts by word timestamp. |
| **5** | `01:38.43 – 01:48.87` | Narrator | Every microsecond span streams into eight ClickHouse MergeTree tables, backed by EU residency, GDPR erasure, 112 safety guardrails, and Aikido DevSecOps. |
| **5** | `01:49.11 – 01:56.26` | Narrator | Six partners, one seamless escape — and even this voiceover was generated live with Gradium. Backrooms: the call that saves your night. |

---

## Real Measured Telemetry Featured (from `backend/telemetry_fallback/`)
- **Opening Greeting TTFA:** `0.02 ms` (range `0.007 – 0.025 ms` across recent calls)
- **Vonage Barge-In Clear ACK:** `64.1 ms` p50 · `72.5 ms` p95 (`14` live interrupts)
- **Speculative VAD Savings:** `138 ms` p50 (up to `1,020 ms`)
- **Logged Volume:** `21` calls · `91` turns · `341` spans across `8` ClickHouse `MergeTree` tables

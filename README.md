# BACKROOMS (Lifeline) — Real-Time AI Social Exit Call System

> **"The call that saves your night."** — `SOCIAL EXIT SYSTEM // LVL 00`

**BACKROOMS** (built by **Team YingYang**) is a native iOS (SwiftUI / Swift 6) + ultra-low-latency Python (FastAPI / `uvloop`) voice-agent system that places a **real outbound PSTN phone call** to your phone on a countdown timer, displays the selected persona's name on your native iPhone incoming call screen, and holds a **live, natural, interruptible (barge-in) two-way conversation** in **5 languages** (`EN`, `DE`, `FR`, `ES`, `PT`) grounded in real-time local news.

[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](backend/pyproject.toml)
[![FastAPI](https://img.shields.io/badge/FastAPI-Async%20%2B%20uvloop-009688?logo=fastapi&logoColor=white)](backend/app/main.py)
[![SwiftUI](https://img.shields.io/badge/iOS-SwiftUI%20%2F%20Swift%206-F05138?logo=swift&logoColor=white)](YingYang/App/LifelineApp.swift)
[![Partners](https://img.shields.io/badge/Tech%20Partners-6%20Integrated-DFD158)](#technology-partners-6--6)
[![Tests](https://img.shields.io/badge/Backend%20Tests-34%20Passing-43D17A)](#testing--quality-verification)

---

## Demo Video & Live Presentation

> **[Watch the 2-Minute Demo Video (Loom / Video Link)](INSERT_DEMO_VIDEO_URL_HERE)**
> *(Replace the placeholder URL above with your recorded 2-minute Loom walkthrough before SUN 14:00 submission.)*

### Quick Navigation
- [Problem & Solution](#problem--solution)
- [Technology Partners (6 / 6)](#technology-partners-6--6)
- [System Architecture](#system-architecture)
- [Key Engineering Innovations](#key-engineering-innovations)
- [iOS App Walkthrough (6 Screens)](#ios-app-walkthrough-6-screens)
- [Complete Tech Stack](#complete-tech-stack)
- [API & WebSocket Reference](#api--websocket-reference)
- [ClickHouse Telemetry & Latency Diagnostics](#clickhouse-telemetry--latency-diagnostics)
- [Security, Privacy (GDPR) & Safety](#security-privacy-gdpr--safety)
- [Setup & Installation](#setup--installation)
- [Testing & Quality Verification](#testing--quality-verification)
- [Repository Structure](#repository-structure)
- [Team & Submission Checklist](#team--submission-checklist)

---

## Problem & Solution

### The Problem
Everyone has been trapped in an awkward date, an endless meeting, or an uncomfortable social interaction where politely excusing yourself feels impossible. Existing "fake call" apps fail immediately under real-world scrutiny:
- They render fake UI overlays instead of real carrier phone calls (no native iOS call screen, lock-screen banner, or watch/car handoff).
- They play static, pre-recorded clips that break the illusion the second you speak or someone nearby listens.
- They offer generic, unbelievable excuses disconnected from what is actually happening in your city right now.

### Our Solution
**BACKROOMS** delivers a believable, carrier-grade AI escape call engineered end-to-end for sub-second conversational latency:
1. **Real PSTN Phone Calls (Vonage EU):** Your phone rings with a real carrier call after your chosen countdown (`10s` stage demo preset, `1m`, `5m`, `15m`, `30m`, or custom).
2. **Native iPhone Caller ID Sync:** Before the call rings, the iOS app optionally updates a single managed contact via `CNContactStore` for the outbound line so your iPhone displays the exact caller persona name (e.g., `MOM`, `CHLOE (ROOMMATE)`, `MARCUS (BOSS)`).
3. **Psycholinguistic Expressive Voices (Gradium EU + DSP):** Casts from **180+ live-verified Gradium voices** mapped across `Gender × Age (20S–50S+) × Emotion (PANICKED, FRANTIC, RUSHED, URGENT, WORRIED) × 5 Languages`, paired with a custom real-time acoustic DSP processor (Lombard vocal-effort EQ, pause compression, WSOLA tempo/pitch shaping).
4. **Sub-Second Interruptible Dialogue (Google DeepMind Gemini):** Streams responses via `google-genai` with two-stage **Speculative VAD** (overlapping LLM TTFT with Gradium's 80 ms Semantic VAD) and instant **Vonage barge-in** (`{"action": "clear"}`) when you talk over the caller.
5. **Real-Time Local News Grounding (Tavily):** Scans today's local city news and transit/weather disruptions to weave fresh, hyper-believable motivations and pre-synthesize a **0 ms opening greeting** during the countdown/ringing window.
6. **Full-Pipeline Telemetry (ClickHouse):** Records microsecond stage spans, token usage, speculative VAD hit rates, and barge-in clear ACKs into 8 ClickHouse `MergeTree` tables, analyzed by an automated cold-path `LatencyDiagnosticianAgent`.

---

## Technology Partners (6 / 6)

The hackathon requires a minimum of **4 partner technologies**. BACKROOMS integrates **5 runtime partner APIs deeply into the live product** plus **Aikido Security** for DevSecOps posture:

| # | Partner | Layer | APIs / Models Used | Role in BACKROOMS | Primary Code Evidence |
| :-: | :--- | :--- | :--- | :--- | :--- |
| **1** | **Gradium** | EU Real-Time Speech (ASR & TTS) | `wss://eu.api.gradium.ai/api/speech/asr`<br>`wss://eu.api.gradium.ai/api/speech/tts`<br>`gradium-tts-beta-202611` (`pcm_16000` & `pcm_48000`) | 80 ms multi-horizon Semantic VAD (`step` frames), streaming ASR across 5 languages (`en, de, fr, es, pt`), 180+ voice matrix (`Gender × Age × Emotion`), acoustic `json_config` (`padding_bonus`, `temp`), `<break>` prosody, word timestamps for barge-in clipping, and pre-warmed TTS WebSockets. | [`providers/gradium/client.py`](backend/app/providers/gradium/client.py)<br>[`voice/voice_profile.py`](backend/app/voice/voice_profile.py)<br>[`voice/audio_dynamics.py`](backend/app/voice/audio_dynamics.py) |
| **2** | **Google DeepMind** | Hot-Path Streaming LLM & Warm-Path Agents | `google-genai` Async SDK (`aio.models.generate_content_stream` & `aio.interactions.create`)<br>`gemini-3.5-flash-lite` (supports `gemini-2.5/3/4`) | Ultra-low-TTFT live phone dialogue with adaptive `ThinkingConfig` (`MINIMAL` / `thinking_budget=0`), `end_call` function calling, stateless Interactions API for in-character opening lines, 48 kHz voice preview scripts, and news-grounded motivation drafting. | [`providers/llm/gemini_provider.py`](backend/app/providers/llm/gemini_provider.py)<br>[`voice/prompts.py`](backend/app/voice/prompts.py)<br>[`agents/motivation_news_agent.py`](backend/app/agents/motivation_news_agent.py) |
| **3** | **Vonage** | EU PSTN Telephony & Number Verification | Vonage Voice API EU (`api-eu.vonage.com/v1/calls`, RS256 JWT)<br>NCCO WebSocket (`audio/l16;rate=16000`)<br>Vonage Verify v2 (`api.nexmo.com/v2/verify`) | Real outbound PSTN calls, 20 ms (640 B) bidirectional L16 PCM media streaming, instant barge-in queue clearing (`{"action":"clear"}` → `websocket:cleared`), 6-digit SMS OTP ownership checks (`+49`), and HS256-verified status webhooks. | [`providers/vonage/client.py`](backend/app/providers/vonage/client.py)<br>[`voice/pacer.py`](backend/app/voice/pacer.py)<br>[`api/v1/router.py`](backend/app/api/v1/router.py) |
| **4** | **Tavily** | Real-Time Web & Local News Grounding | HTTP/2 Async Search API (`api.tavily.com/search`) | **Caller Editor (`MotivationNewsAgent`):** Dual parallel daily local-news queries with country boost, social-domain exclusion, false-positive filtering, and 180 s TTL cache.<br>**Warm Ringing Path (`EscapeContextAgent`):** Parallel city transit (S-Bahn/U-Bahn/DB) & weather disruption grounding during the countdown/ringing window (0 ms hot-path overhead). | [`providers/tavily/client.py`](backend/app/providers/tavily/client.py)<br>[`agents/motivation_news_agent.py`](backend/app/agents/motivation_news_agent.py)<br>[`agents/escape_context_agent.py`](backend/app/agents/escape_context_agent.py) |
| **5** | **ClickHouse** | Columnar Telemetry & Latency Analytics | ClickHouse 24.8 HTTP API (`JSONEachRow`, `async_insert=1&wait_for_async_insert=0`) | Non-blocking `TelemetryBatcher` (500 ms / 1,000-row batches + local JSONL fallback) writing to 8 `MergeTree` tables (`spans`, `turn_summary`, `llm_requests`, `tts_requests`, `stt_sessions`, `transcript_turns` with `ZSTD(3)` & 30-day TTL, `call_summary`, `call_events`). Powers `LatencyDiagnosticianAgent` and GDPR synchronous erasure. | [`providers/clickhouse/schema.sql`](backend/app/providers/clickhouse/schema.sql)<br>[`providers/clickhouse/batch_writer.py`](backend/app/providers/clickhouse/batch_writer.py)<br>[`agents/latency_diagnostician_agent.py`](backend/app/agents/latency_diagnostician_agent.py) |
| **6** | **Aikido** | DevSecOps & AppSec Posture | Aikido Security (Repository SAST, SCA / Dependency, Secrets & Container Scanning) | Continuous security scanning of the public GitHub repository, Python/Dockerfile dependencies, and secret-leak prevention alongside strict repo hygiene (`.gitignore` blocking `.env`, `*.pem`, `*private*.key`, `secrets/`), signed JWT auth, and GDPR data controls. | [`.gitignore`](.gitignore)<br>[`backend/Dockerfile`](backend/Dockerfile)<br>[`backend/app/core/security.py`](backend/app/core/security.py) |

---

## System Architecture

Real-time voice agents degrade rapidly (+300–800 ms) when heavy agent orchestration or synchronous database/analytics writes sit on the live audio loop. BACKROOMS splits execution strictly into three isolated planes: **Warm Path**, **Hot Path**, and **Cold Path**.

```mermaid
flowchart TB
    subgraph Client["iOS App (SwiftUI · Swift 6 · SwiftData · Zero 3rd-Party Deps)"]
        UI["6-Screen Backrooms UI\nPhoneSetup · PersonaLibrary · CallerEditor\nScheduleCall · ActiveCountdown · Settings"]
        CID["CallerContactSyncService\n(CNContactStore Native Caller ID)"]
        SData["SwiftData + KeychainStore\nOffline-First Persistence"]
        UI --> CID
        UI --> SData
    end

    subgraph Control["FastAPI Control Plane (Python 3.12 · uvloop)"]
        API["REST API + SSE Event Stream\nAuth · Callers · Calls · Privacy · Insights"]
        DB[("SQLite / PostgreSQL\nAsync SQLAlchemy 2.0")]
        BUS["InMemoryRuntimeBus\nCall Locks · Rate Limits · SSE · Greeting PCM Cache"]
        API --> DB
        API --> BUS
    end

    subgraph Warm["Warm & Interactive Path (0 ms Hot-Path Overhead)"]
        MNA["MotivationNewsAgent\nDual Tavily Local News + Gemini Interactions API"]
        ECA["EscapeContextAgent (Ringing Window)\nTavily Grounding + Gemini Opening + Gradium Pre-Synth"]
        TAV["Tavily Search API (HTTP/2)"]
        MNA --> TAV
        ECA --> TAV
    end

    subgraph Hot["Hot Path — Live Voice Gateway (asyncio.TaskGroup)"]
        VON["Vonage EU PSTN\nWSS L16 16kHz (20ms / 640B)\n+ Barge-In clear/cleared"]
        ASR["Gradium EU ASR (24kHz)\n2:3 Upsampler + 80ms Semantic VAD"]
        SPEC["SpeculativeTurnManager\n0.55 Speculate · <0.40 Abort · 0.80 Commit"]
        GEM["Google DeepMind Gemini\ngenerate_content_stream + end_call Tool"]
        CHK["AdaptiveSentenceChunker\nFirst Chunk: 5-7 Words"]
        TTS["Pre-Warmed Gradium EU TTS\ngradium-tts-beta-202611 (pcm_16000)"]
        DSP["StreamingAudioDynamicsProcessor\nStateful Lombard EQ + Loudness + Limiter"]
        PAC["MonotonicAudioPacer\n20ms Frames + Word-Timestamp Barge-In Clip"]

        VON -->|"Inbound 16kHz PCM"| ASR
        ASR -->|"80ms VAD + Partials"| SPEC
        SPEC -->|"Eager Token Stream"| GEM
        SPEC -.->|"Pre-warm WS"| TTS
        GEM --> CHK
        CHK --> TTS
        TTS --> DSP
        DSP --> PAC
        PAC -->|"Outbound 16kHz PCM + clear"| VON
    end

    subgraph Cold["Cold Path — Async Telemetry & Diagnostics"]
        BATCH["TelemetryBatcher\n500ms / 1000-row Async Flush\n(JSONL Fallback)"]
        CH[("ClickHouse 24.8\n8 MergeTree Tables\nlifeline_telemetry")]
        DIAG["LatencyDiagnosticianAgent\np50/p95 Bottleneck & Tuning Report"]
        BATCH --> CH
        CH --> DIAG
    end

    UI <-->|"HTTPS JSON + SSE"| API
    API --> MNA
    API --> ECA
    ECA -->|"Pre-Synth PCM (0ms Greeting)"| BUS
    BUS --> PAC
    API -->|"Outbound Call + NCCO"| VON
    VON -->|"HS256 Event Webhooks"| API
    Hot -.->|"Non-Blocking Emit"| BATCH
    Warm -.->|"Grounding Events"| BATCH
    DIAG -->|"GET /v1/insights/latency"| API
```

---

## Key Engineering Innovations

### 1. Two-Stage Speculative VAD & Pre-Warmed TTS WebSockets
Implemented in [`speculative_turn_manager.py`](backend/app/voice/speculative_turn_manager.py) and [`session.py`](backend/app/voice/session.py):
- Gradium EU ASR emits `step` frames every **80 ms** carrying multi-horizon `inactivity_prob` values (selecting the `1.0 s` horizon for responsive turn-taking).
- **Stage 1 — Speculate (`inactivity_prob >= 0.55`):** With a non-empty partial transcript, `SpeculativeTurnManager` immediately launches the Gemini `generate_content_stream` request into an in-memory token buffer **and** `CallSession._ensure_prewarmed_tts()` opens a Gradium TTS WebSocket in parallel.
- **Stage 2A — Abort (`inactivity_prob < 0.40`):** If the user keeps talking, the speculative Gemini task is cancelled cleanly (`speculative_aborted=True`) with zero audio leaked.
- **Stage 2B — Commit (`inactivity_prob >= 0.80` or final transcript with ≥ 65% Jaccard token similarity):** Buffered LLM tokens flush immediately into `AdaptiveSentenceChunker` and the already-connected Gradium TTS stream (`tts_ws_connect` ~0 ms), saving **150–250 ms** per turn (`speculative_saved_ms`).

### 2. Zero-Resample Outbound Audio, Adaptive Chunking & Instant Barge-In
Implemented in [`chunker.py`](backend/app/voice/chunker.py), [`pacer.py`](backend/app/voice/pacer.py), and [`gradium/client.py`](backend/app/providers/gradium/client.py):
- **Adaptive First-Chunk Splitting:** `AdaptiveSentenceChunker` strips any accidental markdown/emojis and emits the **first speech chunk at 5–7 words** (or first punctuation) to minimize time-to-first-audio, then switches to natural sentence boundaries for smooth prosody.
- **Exact Audio Framing:** Inbound 16 kHz Vonage PCM is upsampled cleanly (`2:3` linear interpolation) to Gradium ASR's native 24 kHz rate; outbound Gradium TTS streams native `pcm_16000` (16-bit LE mono) directly to `MonotonicAudioPacer`, which paces exact **20 ms / 640-byte** frames on a monotonic nanosecond clock.
- **Barge-In & Transcript Clipping:** When caller speech is detected while the AI is speaking, `CallSession._handle_barge_in()` cancels the active LLM/TTS turn, flushes the pacer, sends `{"action": "clear"}` to Vonage, measures the round-trip `websocket:cleared` ACK (`barge_in_clear_ack_ms`), and clips the stored assistant transcript using Gradium's **word timestamps** so Gemini's conversation history reflects *only* what the user actually heard.

### 3. Psycholinguistic Voice Matrix & Real-Time Acoustic DSP
Implemented in [`voice_profile.py`](backend/app/voice/voice_profile.py) and [`audio_dynamics.py`](backend/app/voice/audio_dynamics.py):
- **180+ Curated Voices:** Every `(Language, Gender, Age, Emotion)` tuple resolves to a live-verified Gradium speaker ID across **5 languages** (`en, de, fr, es, pt`), **3 genders** (`FEMALE, MALE, NEUTRAL`), **4 age cohorts** (`20S, 30S, 40S, 50S+`), and **5 urgency states** (`PANICKED, FRANTIC, RUSHED, URGENT, WORRIED`).
- **Coordinated Prompt + Prosody + Acoustic Shaping:**
  - **Gemini Direction Block:** Injects emotion-specific speech mechanics (breathless bursts, clipped fragments, hesitations, generational lexicon) without ever emitting stage directions or SSML.
  - **Gradium Prosody & `json_config`:** Tunes `padding_bonus` (`[-3.55, +0.95]`) and `temp` (`[0.85, 1.30]`) plus Gradium-native `<break time="..." />` timing.
  - **DSP Engine (`numpy` + `scipy`):**
    - *Pre-synthesized utterances & 48 kHz previews (`process_utterance_pcm`):* Silence pause compression (5 ms crossfades), artifact-free **WSOLA** time-stretching + pitch-tension shift, Lombard vocal-effort & age resonance biquad EQ (high-pass, 2.8 kHz presence, 230 Hz warmth, 5.8 kHz older-adult smoothing), RMS loudness targeting (`-11.0 dBFS` for `FRANTIC` down to `-20.0 dBFS` for `WORRIED`), and `tanh` soft limiting.
    - *Live streaming calls (`StreamingAudioDynamicsProcessor`):* Stateful zero-latency chunk-by-chunk SOS filter (`zi` preserved across WebSocket frames for zero clicks), dead-air capping for high-urgency emotions, and smooth gain tracking.

### 4. Warm-Path Local News Grounding & 0 ms Opening Greeting
Implemented in [`motivation_news_agent.py`](backend/app/agents/motivation_news_agent.py) and [`escape_context_agent.py`](backend/app/agents/escape_context_agent.py):
- **In the Caller Editor (`POST /v1/callers/suggest-motivation`):** `MotivationNewsAgent` runs two parallel Tavily queries (localized city news with country boost + breaking `topic="news"`, `time_range="day"`, excluding social domains and filtering false positives like US *"New Berlin"*), caches results for 180 s, and asks Gemini (Interactions API) to weave an emotion-compatible headline into a realistic caller motivation — displaying the matched news headline badge right in the iOS app.
- **During the Countdown/Ringing Window (`EscapeContextAgent`):** Runs concurrently with `delay_seconds` so that Gemini generates the first-person opening phone line, Gradium pre-synthesizes the PCM audio, and `InMemoryRuntimeBus` caches it for **~0 ms Time-to-First-Audio** the instant the user picks up.

### 5. Real-Time Latency Budget (Voice-to-Voice)

| Pipeline Stage | Target Budget | Optimization Technique |
| :--- | :---: | :--- |
| **Endpointing (Gradium 80 ms Semantic VAD)** | 80–160 ms effective | Overlapped via two-stage speculative launch at `0.55` |
| **STT Finalize (Gradium EU ASR)** | ≤ 60 ms | Continuous 24 kHz streaming |
| **LLM TTFT (Gemini Flash Lite)** | 150–260 ms raw (~0–120 ms effective) | `thinking_budget=0` / `MINIMAL` + speculative pre-start |
| **First-Chunk Buffering (`AdaptiveSentenceChunker`)** | 20–60 ms | Aggressive 5–7 word / early punctuation boundary |
| **TTS Connect + TTFB (Gradium EU TTS)** | ~0 ms connect + 50–120 ms TTFB | Pre-warmed TTS WebSocket + native `pcm_16000` |
| **Audio Pacer First Frame (`MonotonicAudioPacer`)** | ≤ 20 ms | Exact 640-byte monotonic 20 ms framing |
| **Total Gateway Voice-to-Voice** | **p50: 420–550 ms · p95 ≤ 950 ms** | Continuously audited by `LatencyDiagnosticianAgent` |

---

## iOS App Walkthrough (6 Screens)

Built with **SwiftUI + Observation (`@Observable`) + SwiftData + Zero Third-Party Packages**, styled in the custom Figma-driven **Direction A · Liminal Dark** design system (`VT323` + `IBM Plex Mono`, 48 pt dropped-ceiling grid, VHS phosphor glow, `InfiniteCorridorLogo`).

| Screen | View | What It Does |
| :--- | :--- | :--- |
| **01 · Phone Setup** | [`PhoneSetupView.swift`](YingYang/Features/PhoneSetup/View/PhoneSetupView.swift) | Registers the user's target E.164 phone line (`PUT /v1/me/phone`) and arms the app. |
| **02 · Persona Library** | [`PersonaLibraryView.swift`](YingYang/Features/PersonaLibrary/View/PersonaLibraryView.swift) | Offline-first SwiftData library of AI caller personas (`LVL 01`–`LVL NN`), seeded with 4 defaults (`MOM`, `CHLOE (ROOMMATE)`, `MARCUS (BOSS)`, `DAVE (DELIVERY)`), with swipe/tap to schedule, edit, or create new callers. |
| **03 · Caller Editor** | [`CallerEditorView.swift`](YingYang/Features/CallerEditor/View/CallerEditorView.swift) | Configure Name, Gender, Age Group (`20S`–`50S+`), swipeable Voice Urgency carousel with **live 48 kHz Gradium HD audio preview** (`POST /v1/voices/preview`), and **`[ GENERATE NEW MOTIVATION ]`** powered by Tavily local news + Gemini with a green `LOCAL NEWS MATCH` headline strip. |
| **04 · Schedule Exit Call** | [`ScheduleCallSheetView.swift`](YingYang/Features/ScheduleCall/View/ScheduleCallSheetView.swift) | Pick a delay (`10S` stage demo preset, `1 MIN`, `5 MIN`, `15 MIN`, `30 MIN`, or `CUSTOM` mm:ss), toggle **Native Caller ID Display**, and hit `[ TRIGGER EXIT CALL ]`. |
| **05 · Active Countdown** | [`ActiveCountdownView.swift`](YingYang/Features/ActiveCountdown/View/ActiveCountdownView.swift) | Full-screen VHS viewfinder countdown showing armed Caller ID name (`< LOCK PHONE & PLACE ON TABLE`), plus an instant `ABORT EXIT CALL` button (`POST /v1/calls/{id}/cancel`) if plans change. |
| **06 · Settings** | [`SettingsView.swift`](YingYang/Features/Settings/View/SettingsView.swift) | Update target phone line, manage iOS Contacts Caller ID permission/cleanup, and switch live between **Simulated (Offline Demo)** and **Live Backend (FastAPI)** with custom local/Cloudflare Tunnel URL and `/healthz` diagnostics. |

### Suggested 2-Minute Live Demo Flow
1. **0:00–0:20 — Hook & Persona Library:** Show the Backrooms Liminal Dark UI and pre-configured callers (`MOM`, `CHLOE`, `MARCUS`, `DAVE`).
2. **0:20–0:50 — Create Custom Caller (Tavily + Gemini + Gradium 48 kHz):** Tap `[ + NEW CALLER ]`, pick `FEMALE · 20S · PANICKED`, tap `[ GENERATE NEW MOTIVATION ]` to show a real **Tavily local news headline** woven into the excuse, then tap a Voice card to play the live **Gradium expressive 48 kHz WAV preview**.
3. **0:50–1:10 — Arm `10S` Stage Demo Preset & Caller ID Sync:** Tap the caller → select **`10S`** → show `CALLER ID DISPLAY: ON` → tap `[ TRIGGER EXIT CALL ]` → lock the iPhone during the countdown.
4. **1:10–1:45 — Live Carrier PSTN Call & Barge-In (Vonage + Gradium + Gemini):** The iPhone rings natively displaying the persona's name! Answer on speakerphone: hear the **0 ms pre-synthesized opening**, talk back naturally, and **interrupt (barge-in)** mid-sentence to prove instant audio clearing.
5. **1:45–2:00 — Architecture & ClickHouse Telemetry Proof:** Show `/healthz` + `GET /v1/insights/latency` (ClickHouse stage-wise p50/p95, speculative hit rate, barge-in ACK) and close with the 6-partner architecture summary.

---

## Complete Tech Stack

### Backend (`backend/`)
| Category | Technology | Purpose |
| :--- | :--- | :--- |
| **Runtime & Web** | Python 3.12+, FastAPI, Uvicorn (`uvloop`, `httptools`) | Async REST API, SSE streaming, WebSocket voice gateway |
| **Validation & Config** | Pydantic v2, `pydantic-settings` | Strict typed schemas, alias compatibility, `.env` loading |
| **Networking** | `httpx[http2]`, `websockets` | Persistent HTTP/2 (Vonage, Tavily, ClickHouse) & full-duplex WSS (Gradium) |
| **LLM SDK** | `google-genai` (`genai.Client().aio`) | Gemini streaming dialogue (`generate_content_stream`) & Interactions API |
| **Audio DSP** | `numpy`, `scipy` (`scipy.signal`) | WSOLA time-stretching, biquad SOS EQ, pause compression, soft-clip limiter |
| **Persistence** | SQLAlchemy 2.0 (async), `aiosqlite`, `asyncpg`, PostgreSQL 16 | Users, custom callers, verified numbers, consents, calls, transcripts |
| **Analytics** | ClickHouse 24.8 (`MergeTree`, `JSONEachRow` HTTP) | Non-blocking stage telemetry, LLM/TTS/STT metrics, latency diagnostics |
| **Security** | `PyJWT`, `cryptography`, BLAKE2b (`hashlib`) | HS256 user/webhook JWTs, RS256 Vonage app JWTs, pseudonymized `user_hash` |
| **Testing** | `pytest`, `httpx` / FastAPI `TestClient` | 34 automated unit & integration tests with deterministic fake providers |

### iOS Client (`YingYang/`)
| Category | Technology | Purpose |
| :--- | :--- | :--- |
| **UI & Architecture** | SwiftUI, Swift 6 Concurrency (`MainActor` isolation), Modular MVVM | 133 Swift files across 14 feature modules with strict clean boundaries |
| **State & Persistence** | Observation (`@Observable`), SwiftData (`@Model`), Keychain (`Security`), `UserDefaults` | Offline-first persona storage, secure JWT storage, reactive view models |
| **Networking** | Native `URLSession` (`actor DefaultAPIClient`), Custom `SSEClient` | Zero third-party networking dependencies; live & simulated repository switching |
| **Native iOS Frameworks** | `Contacts` (`CNContactStore`), `AVFoundation` (`AVAudioPlayer` / `AVSpeechSynthesizer`), `AuthenticationServices` (`ASWebAuthenticationSession`), `UserNotifications`, `UIKit` haptics | Native incoming Caller ID contact sync, 48 kHz WAV voice preview playback, Google OAuth PKCE, local notifications & haptic cues |
| **Design System** | W3C Design Tokens JSON (`design-tokens/*.tokens.json`) + `scripts/generate_tokens.py` + `scripts/verify_design_system.py` | Automated Swift theme codegen (`Backrooms Liminal Dark`, `Obsidian Stealth`, `Nordic Daylight`) with static lint enforcement banning raw colors/fonts/radii in feature views |

### Infrastructure & DevSecOps (`infra/`, `scripts/`)
- **Docker & Docker Compose:** Single-command local stack (`clickhouse/clickhouse-server:24.8-alpine`, `postgres:16-alpine`, `backend` Python 3.12-slim container with healthchecks).
- **Cloudflare Tunnel (`cloudflared`):** Zero-config HTTPS/WSS public ingress for Vonage EU WebSocket callbacks and physical iPhone testing.
- **Aikido Security:** Automated DevSecOps code, dependency, container, and secret scanning.

---

## API & WebSocket Reference

Base URL: `http://localhost:8000` (local uvicorn) or `http://localhost:8080` (Docker Compose). Interactive OpenAPI docs are automatically available at `GET /docs`.

### REST & SSE Endpoints

| Group | Method & Path | Auth | Description |
| :--- | :--- | :---: | :--- |
| **Health** | `GET /healthz` | Public | Returns runtime mode (`live` / `fake`) and per-provider status (`gemini`, `gradium`, `vonage`, `tavily`, `clickhouse`). |
| **Auth** | `POST /v1/auth/google` | Public | Verifies Google ID token and mints HS256 `access_token` + `refresh_token`. |
| **Auth** | `POST /v1/auth/dev` | Public* | Developer quick login (*only when `DEV_AUTH_ENABLED=true`). |
| **Auth** | `POST /v1/auth/refresh` | Refresh JWT | Issues fresh access + refresh tokens. |
| **Auth** | `GET /v1/me` | Bearer JWT | Returns user profile, `user_hash`, `verified_phone`, `caller_from_number`, and consent summary. |
| **Phone** | `PUT /v1/me/phone` | Bearer JWT | Direct E.164 target phone registration/update (Backrooms Screen 01 & 06). |
| **Phone** | `POST /v1/phone/verify/start` | Bearer JWT | Starts Vonage Verify v2 6-digit SMS OTP for strict German `+49` E.164 numbers (rate-limited: 5 / 5 min). |
| **Phone** | `POST /v1/phone/verify/check` | Bearer JWT | Checks OTP code and marks the `+49` line verified. |
| **Catalog** | `GET /v1/personas` | Public | Lists the 3 built-in Lifeline personas (`boss`, `mom`, `courier`) across all 5 languages. |
| **Catalog** | `GET /v1/scenarios` | Public | Lists the 3 built-in escape scenarios (`boring_meeting`, `bad_date`, `unwanted_chat`). |
| **Callers** | `GET /v1/callers` | Bearer JWT | Lists user's custom Backrooms callers (auto-seeds 4 defaults on first fetch). |
| **Callers** | `POST /v1/callers` | Bearer JWT | Creates a new custom caller persona (`name`, `gender`, `age`, `voice`, `motivation`). |
| **Callers** | `PUT /v1/callers/{caller_id}` | Bearer JWT | Updates an existing custom caller persona. |
| **Callers** | `DELETE /v1/callers/{caller_id}` | Bearer JWT | Deletes a custom caller persona. |
| **AI Studio** | `POST /v1/callers/suggest-motivation` | Bearer JWT | Runs `MotivationNewsAgent` (Tavily local news + Gemini Interactions API) and returns `motivation`, `used_local_news`, `news_headline`, `news_url`. |
| **AI Studio** | `POST /v1/voices/preview` | Bearer JWT | Generates a persona-tailored script via Gemini, synthesizes 48 kHz HD audio via Gradium + WSOLA/EQ DSP, and streams `audio/wav` with diagnostic `X-Voice-*` headers. |
| **Calls** | `POST /v1/calls/backrooms` | Bearer JWT | Schedules a Backrooms exit call with custom caller, voice urgency, motivation, and `delay_seconds` (`0–3600`). Triggers warm-path preparation + Vonage dial. |
| **Calls** | `POST /v1/calls/escape` | Bearer JWT | Schedules a classic Lifeline escape call to a verified `+49` number with persona/scenario/city. |
| **Calls** | `GET /v1/calls` | Bearer JWT | Returns user's 50 most recent calls. |
| **Calls** | `GET /v1/calls/{call_id}` | Bearer JWT | Fetches call status, alibi, duration, and Vonage UUID. |
| **Calls** | `POST /v1/calls/{call_id}/cancel` | Bearer JWT | Aborts countdown task, stops active session, hangs up Vonage call, and emits SSE cancellation. |
| **Calls** | `GET /v1/calls/{call_id}/transcript` | Bearer JWT | Returns turn-by-turn transcript (including `clipped_by_barge_in` and `played_ms`). Returns `403` unless `transcript_storage` consent is granted. |
| **Calls (SSE)** | `GET /v1/calls/{call_id}/events` | Bearer JWT | Server-Sent Events stream (`call.snapshot`, `call.scheduled`, `call.grounded`, `call.status`, `voice.barge_in`, `voice.barge_in_cleared`, `call.cancelled`, `call.failed`). |
| **Privacy** | `GET /v1/me/consents` | Bearer JWT | Retrieves `telemetry_metrics`, `transcript_storage`, and `web_grounding` consent flags. |
| **Privacy** | `PUT /v1/me/consents` | Bearer JWT | Updates consent flags; revoking `transcript_storage` immediately purges stored user transcripts. |
| **Privacy** | `DELETE /v1/me` | Bearer JWT | Full GDPR erasure: stops active calls, deletes SQL rows, and purges `user_hash` from telemetry buffers, JSONL fallbacks, and ClickHouse. |
| **Insights** | `GET /v1/insights/latency` | Bearer JWT | Runs `LatencyDiagnosticianAgent` over ClickHouse telemetry to return p50/p95 stage breakdown, speculative hit rate, barge-in ACK p95, and recommendations. |
| **Webhook** | `POST /webhooks/vonage/event` | Vonage HS256 JWT | Receives Vonage call lifecycle events (`started`, `ringing`, `answered`, `completed`, `failed`, `busy`, etc.) and updates DB + SSE subscribers. |

### Voice WebSocket Protocol
- **Endpoint:** `WSS /v1/voice/ws/{call_id}` (connected by Vonage NCCO `action: "connect"`)
- **Binary Frames:** 16-bit signed Little-Endian Mono PCM at `16000 Hz` (`audio/l16;rate=16000`), 20 ms = 640 bytes/frame.
- **Control Text Frames:**
  - Server → Vonage: `{"action": "clear"}` on caller barge-in.
  - Vonage → Server: `{"event": "websocket:cleared"}` (completes `barge_in_clear_ack_ms` measurement), `{"event": "websocket:dtmf", "digit": "..."}`.

---

## ClickHouse Telemetry & Latency Diagnostics

Schema defined in [`backend/app/providers/clickhouse/schema.sql`](backend/app/providers/clickhouse/schema.sql) (`lifeline_telemetry` database, all `MergeTree`, partitioned by `toYYYYMM(created_at)`):

| Table | Purpose & Key Columns |
| :--- | :--- |
| `spans` | Fine-grained millisecond spans per turn (`endpoint`, `tts_ws_connect`, `llm_ttft`, `tts_ttfb`) with `provider` and `metadata_json` (e.g., `{"prewarmed":true}`). |
| `turn_summary` | Per-turn `endpoint_ms`, `stt_ms`, `llm_ttft_ms`, `thinking_ms`, `tts_ttfb_ms`, `total_turn_ms`, `speculative_triggered`, `speculative_hit`, `speculative_aborted`, `speculative_saved_ms`, `barge_in_occurred`, `barge_in_clear_ack_ms`. |
| `llm_requests` | Model, `thinking_budget`, `ttft_ms`, `thinking_ms`, `total_ms`, `input_tokens`, `cached_tokens`, `output_tokens`, `thoughts_tokens`, `tool_called`. |
| `tts_requests` | `voice_id`, `language`, `sample_rate`, `ttfb_ms`, `total_ms`, `characters`, `audio_bytes`, `audio_ms`, `chunks_count`, `flushes_count`. |
| `stt_sessions` | `frames_sent`, `audio_ms`, `vad_events_count`, `partials_count`, `finals_count`, `avg_vad_step_ms`. |
| `transcript_turns` | **Consent-gated** (`transcript_storage=True` only), `CODEC(ZSTD(3))`, automatic **`TTL toDateTime(created_at) + INTERVAL 30 DAY`**, tracks `clipped_by_barge_in` and `played_ms`. |
| `call_summary` | Guaranteed write in `finally` block: `status`, `end_reason`, `duration_ms`, `turns_count`, `greeting_ttfa_ms`, `speculative_hits`, `speculative_aborts`, `barge_ins`. |
| `call_events` | Lifecycle & warm-path events (`call.answered`, `warm_path.grounded`, `motivation.news_grounded`, `barge_in.cleared`). |

**Non-Blocking Ingestion:** `TelemetryBatcher` buffers in memory and flushes every `500 ms` or `1,000 rows` via ClickHouse HTTP `INSERT INTO ... FORMAT JSONEachRow` with `async_insert=1&wait_for_async_insert=0`. If `CLICKHOUSE_HOST` is blank or unreachable, it seamlessly falls back to local per-table JSONL files in `CLICKHOUSE_FALLBACK_DIR` so development and offline tests never drop metrics.

---

## Security, Privacy (GDPR) & Safety

- **EU Data Residency:** Vonage Voice (`api-eu.vonage.com`) and Gradium ASR/TTS (`eu.api.gradium.ai`) are explicitly EU-pinned.
- **GDPR Consent by Design:** `transcript_storage` defaults to `false`. Transcripts are never persisted to SQL or ClickHouse unless explicitly opted in; disabling consent immediately deletes stored transcripts.
- **Right to Erasure (`DELETE /v1/me`):** Terminates any live session, cascades SQL deletion, purges in-memory buffers and local JSONL fallbacks, and executes synchronous ClickHouse deletion (`ALTER TABLE ... DELETE WHERE user_hash = '...' SETTINGS mutations_sync = 1`) across all 8 tables.
- **Pseudonymization & Masking:** Telemetry stores only a deterministic 16-char salted BLAKE2b `user_hash` (never raw email or phone). Phone numbers are masked (`+491***789`) in API responses.
- **Authentication & Webhook Verification:** HS256 JWTs for users, Google ID token verification via `oauth2.googleapis.com/tokeninfo`, RS256 Application JWTs for Vonage Voice calls, and HS256 signature verification on Vonage event webhooks.
- **Abuse Prevention:** Sliding-window rate limiting on OTP verification (5 / 5 min) and call triggers (10–20 / 5 min), plus strict E.164 validation.
- **Hardcoded 112 Emergency Guardrail:** Every system prompt in all 5 languages instructs Gemini that if the caller indicates real physical danger, violence, or a medical emergency, it must **immediately break character and direct them to dial `112`**.
- **Secret Hygiene & Aikido DevSecOps:** `.gitignore` excludes `.env`, `.env.*`, `*.pem`, `*private*.key`, `secrets/`, `*.db`, and `*.jsonl`; repository code, dependencies, and containers are continuously vetted with Aikido Security.

---

## Setup & Installation

### Prerequisites
- **Python 3.12+** (for the FastAPI voice gateway)
- **Xcode 16+ / macOS** (to build and run the iOS SwiftUI app on Simulator or physical iPhone)
- **Docker & Docker Compose** *(optional — for one-command ClickHouse + PostgreSQL + Backend)*
- **Cloudflare Tunnel (`cloudflared`)** *(only needed for live Vonage PSTN calls & testing on a physical iPhone)*

---

### Option A: Quickstart — Local Backend (Zero API Keys Required)

Out of the box, `USE_FAKE_PROVIDERS=true` lets you run the full backend, iOS app, voice previews, motivation generator, and WebSocket call simulation **without any external API keys**.

```bash
# 1. Clone the repository
git clone https://github.com/aniloncul/BigTech-Team_YingYang.git
cd BigTech-Team_YingYang/backend

# 2. Create and activate a Python 3.12+ virtual environment
python3.12 -m venv .venv
source .venv/bin/activate

# 3. Install backend dependencies + audio DSP libraries (numpy & scipy)
pip install --upgrade pip
pip install -e ".[all]" numpy scipy

# 4. Create local environment file (defaults to fake providers + SQLite + JSONL fallback)
cp .env.example .env

# 5. Start the FastAPI server on port 8000 (matches iOS Simulator default URL)
uvicorn app.main:app --host 0.0.0.0 --port 8000 --loop uvloop --reload
```

Verify the server is healthy:
```bash
curl http://127.0.0.1:8000/healthz
```
Open interactive Swagger docs at `http://127.0.0.1:8000/docs`.

---

### Option B: Full Stack via Docker Compose (ClickHouse + PostgreSQL + Backend)

Run the full production-like stack with **ClickHouse 24.8** (auto-initialized with [`schema.sql`](backend/app/providers/clickhouse/schema.sql)) and **PostgreSQL 16**:

```bash
# Ensure backend/.env exists
cp backend/.env.example backend/.env

# Launch ClickHouse (:8123/:9000), PostgreSQL (:5432), and FastAPI Backend (:8080)
cd infra
docker compose up --build -d

# Check container health
docker compose ps
curl http://127.0.0.1:8080/healthz
```

> **Note:** When running via Docker Compose (port `8080`), set the Backend URL inside the iOS app's **Settings → Backend Server** to `http://127.0.0.1:8080`.
> *(Also note: [`backend/Dockerfile`](backend/Dockerfile) installs `.[postgres]`; if building the Docker image cleanly with the DSP module [`audio_dynamics.py`](backend/app/voice/audio_dynamics.py), ensure `numpy` and `scipy` are included in the container install step.)*

---

### Option C: Live Mode (Real PSTN Calls with All Partner APIs)

To place real carrier phone calls with **Vonage EU + Gradium EU + Google Gemini + Tavily + ClickHouse**:

1. **Expose your local backend over HTTPS/WSS** (required so Vonage EU can connect to `wss://<tunnel>/v1/voice/ws/{call_id}` and post webhooks):
   ```bash
   brew install cloudflared
   cloudflared tunnel --url http://127.0.0.1:8000
   ```
   Copy the generated `https://<random>.trycloudflare.com` URL.

2. **Place your Vonage RSA private key** in `backend/secrets/vonage_private.key` *(gitignored)*.

3. **Update `backend/.env`** with your real credentials and tunnel URL:
   ```dotenv
   APP_ENV=production
   USE_FAKE_PROVIDERS=false
   DEV_AUTH_ENABLED=true
   PUBLIC_BASE_URL=https://<your-tunnel>.trycloudflare.com

   # Security
   JWT_SECRET=<32-plus-byte-random-secret>
   HASH_SALT=<16-plus-byte-random-salt>

   # Google DeepMind (Gemini)
   GOOGLE_API_KEY=<your-google-ai-studio-key>
   GEMINI_PRIMARY_MODEL=gemini-3.5-flash-lite
   GEMINI_THINKING_BUDGET=0

   # Gradium EU Speech
   GRADIUM_API_KEY=<your-gradium-api-key>
   GRADIUM_EU_ASR_URL=wss://eu.api.gradium.ai/api/speech/asr
   GRADIUM_EU_TTS_URL=wss://eu.api.gradium.ai/api/speech/tts
   GRADIUM_TTS_MODEL=gradium-tts-beta-202611

   # Vonage EU Voice & Verify v2
   VONAGE_API_KEY=<your-vonage-api-key>
   VONAGE_API_SECRET=<your-vonage-api-secret>
   VONAGE_APPLICATION_ID=<your-vonage-app-uuid>
   VONAGE_PRIVATE_KEY_PATH=secrets/vonage_private.key
   VONAGE_FROM_NUMBER=+493012345678
   VONAGE_WEBHOOK_SECRET=<your-vonage-signature-secret>

   # Tavily Local News & Warm Grounding
   TAVILY_API_KEY=<your-tavily-api-key>

   # ClickHouse Telemetry (point to local Docker or ClickHouse Cloud)
   CLICKHOUSE_HOST=127.0.0.1
   CLICKHOUSE_PORT=8123
   CLICKHOUSE_USER=lifeline
   CLICKHOUSE_PASSWORD=lifeline_dev_password
   CLICKHOUSE_DATABASE=lifeline_telemetry
   ```

4. **Start the backend** (`uvicorn app.main:app --host 0.0.0.0 --port 8000 --loop uvloop`) and verify `GET /healthz` shows `"live"` for all 5 providers!

---

### Environment Variables Reference

| Variable | Default | Description |
| :--- | :--- | :--- |
| `USE_FAKE_PROVIDERS` | `true` | Toggle between deterministic offline simulators (`true`) and live partner APIs (`false`). |
| `DEV_AUTH_ENABLED` | `true` | Enables `POST /v1/auth/dev` for local dev / iOS quick bootstrap. |
| `PUBLIC_BASE_URL` | `http://localhost:8080` | Public HTTPS URL used to build Vonage webhook & `wss://` audio gateway URLs. |
| `DATABASE_URL` | `sqlite+aiosqlite:///./lifeline.db` | Async SQLAlchemy DB URL (`postgresql+asyncpg://...` in Docker/prod). |
| `GOOGLE_API_KEY` | `""` | Google Gemini API key (`google-genai`). |
| `GEMINI_PRIMARY_MODEL` | `gemini-3.5-flash-lite` | Primary Gemini model (`gemini-2.5/3/3.5/4` supported with automatic `ThinkingConfig`). |
| `GEMINI_THINKING_BUDGET` | `0` | Hot-path thinking budget (`0` = minimal latency). |
| `GRADIUM_API_KEY` | `""` | Gradium EU Speech API key. |
| `GRADIUM_TTS_MODEL` | `gradium-tts-beta-202611` | Expressive Gradium TTS model (auto-falls back to `default` on error). |
| `AUDIO_SAMPLE_RATE` | `16000` | Telephony L16 PCM sample rate (Hz). |
| `PREVIEW_AUDIO_SAMPLE_RATE` | `48000` | HD WAV sample rate for in-app voice previews (Hz). |
| `VONAGE_API_KEY` / `SECRET` | `""` | Vonage Verify v2 credentials. |
| `VONAGE_APPLICATION_ID` / `PRIVATE_KEY_PATH` | `""` | Vonage Voice API RS256 application credentials. |
| `VONAGE_FROM_NUMBER` | `+493012345678` | Purchased Vonage outbound E.164 caller line. |
| `VONAGE_WEBHOOK_SECRET` | `""` | Optional HS256 secret to verify `POST /webhooks/vonage/event` JWTs. |
| `TAVILY_API_KEY` | `""` | Tavily Search API key for local news & warm-path grounding. |
| `CLICKHOUSE_HOST` / `PORT` | `""` / `8123` | ClickHouse HTTP host/port; leave empty for local JSONL fallback. |
| `CLICKHOUSE_DATABASE` | `lifeline_telemetry` | Target ClickHouse database. |
| `SPECULATIVE_VAD_THRESHOLD` | `0.55` | Gradium VAD inactivity probability to start speculative LLM + pre-warm TTS. |
| `COMMIT_VAD_THRESHOLD` | `0.80` | Gradium VAD inactivity probability to commit buffered tokens to TTS. |
| `ABORT_VAD_THRESHOLD` | `0.40` | Gradium VAD inactivity probability below which speculative LLM aborts. |

---

### Running the iOS App (Xcode)

1. Open the project in Xcode:
   ```bash
   open YingYang.xcodeproj
   ```
2. Select the **`YingYang`** scheme and choose either an **iPhone Simulator** or your **connected physical iPhone** (compatible with a free Apple Personal Team — requires no paid APNs or Sign in with Apple entitlements).
3. Press **`⌘R`** to build and launch.
4. **Configure Backend Connection in-app (Settings icon in top-right):**
   - **Offline Demo (no backend needed):** Select **Simulated (Offline Demo)**.
   - **iOS Simulator + Local Backend:** Select **Live Backend (FastAPI)** and keep `http://127.0.0.1:8000` (or `8080` for Docker Compose).
   - **Physical iPhone + Live Calls:** Select **Live Backend (FastAPI)** and paste your `https://<tunnel>.trycloudflare.com` URL (or LAN IP), then tap **Apply** to run a live `/healthz` check.
5. *(Optional)* Enable **Caller ID Display → ON** and grant Contacts permission so your iPhone automatically shows the chosen persona's name when the Vonage call rings.

---

## Testing & Quality Verification

All tests and static verification checks pass out of the box with zero external API keys required:

### 1. Backend Test Suite (34 Passing Tests)
```bash
cd backend
python3 -m pytest -v
```
Test coverage across 5 suites:
- [`test_api_and_gdpr.py`](backend/tests/test_api_and_gdpr.py) — Health, catalogs, Google/Dev auth, strict `+49` validation, Vonage Verify v2 payload, webhook HS256 JWTs, consent gating, and GDPR `DELETE /v1/me` erasure.
- [`test_backrooms_api.py`](backend/tests/test_backrooms_api.py) — Direct E.164 registration, custom caller CRUD, 48 kHz voice preview, Backrooms call scheduling, countdown abort, and WS voice flow.
- [`test_chunker_and_speculative_vad.py`](backend/tests/test_chunker_and_speculative_vad.py) — Markdown/emoji sanitization, 5–7 word adaptive first-chunk splitting, panicked em-dash boundaries, speculative VAD latency savings & clean abort, and `TurnClock` spans.
- [`test_voice_personalization.py`](backend/tests/test_voice_personalization.py) — 180+ Gradium catalog differentiation across Gender × Age × Emotion × Language, `json_config` tuning, prosody breaks, expressive model fallback, WSOLA/EQ DSP contrast, and Tavily local-news `MotivationNewsAgent` curation.
- [`test_voice_session_and_barge_in.py`](backend/tests/test_voice_session_and_barge_in.py) — 20 ms monotonic audio pacing, Vonage `clear` / `websocket:cleared` ACK timing, warm-path grounding timeout fallback, TTS pre-warming, barge-in transcript clipping, and forced closing farewells.

### 2. Design System Token Generation & Static Guardrails
```bash
# Regenerate SwiftUI theme structs from W3C Design Token JSON files
python3 scripts/generate_tokens.py

# Verify all 14 iOS Feature modules obey enterprise Design System boundaries
# (forbids raw Color(...), .font(.system), hardcoded .padding/.cornerRadius)
python3 scripts/verify_design_system.py
# Expected output: DESIGN_SYSTEM_OK

# Type-check all 133 Swift files against the iOS Simulator SDK (Swift 6 + MainActor)
python3 scripts/verify_ios.py
# Expected output: IOS_TYPECHECK_OK
```

---

## Repository Structure

```text
BigTech-Team_YingYang/
├── README.md                              # Hackathon technical documentation (this file)
├── YingYang.xcodeproj/                    # Xcode project (folder-synchronized Swift 6 target)
├── YingYang-Info.plist                    # Custom fonts (VT323, IBM Plex Mono) & Contacts usage
├── design-tokens/                         # W3C Design Token JSON (Liminal Dark, Obsidian, Nordic)
├── scripts/
│   ├── generate_tokens.py                 # W3C JSON -> GeneratedThemes.swift generator
│   ├── verify_design_system.py            # Enterprise Design System & MVVM folder linter
│   └── verify_ios.py                      # Swift 6 iOS Simulator type-checker
├── infra/
│   └── docker-compose.yml                 # ClickHouse 24.8 + PostgreSQL 16 + FastAPI Backend
├── YingYang/                              # Native iOS App (133 Swift files, 0 third-party deps)
│   ├── App/                               # LifelineApp, AppContainer, AppRouter, BackroomsSessionStore
│   ├── Core/
│   │   ├── DesignSystem/                  # Theme, GeneratedThemes, Components, Catalog
│   │   ├── Network/                       # DefaultAPIClient (actor), SSEClient, AppEnvironment
│   │   ├── Persistence/                   # SwiftData PersonaStore, KeychainStore, UserPreferences
│   │   └── Services/                      # CallerContactSyncService, VoicePreviewAudioService, Auth, Haptics
│   ├── Domain/                            # Entities, Repository Protocols, UseCases
│   ├── Data/                              # Remote & Simulated Repositories, DTOs, Endpoints, Mappers
│   ├── Features/                          # 14 Modular MVVM Features (PhoneSetup, PersonaLibrary,
│   │                                      # CallerEditor, ScheduleCall, ActiveCountdown, Settings, ...)
│   └── Resources/Fonts/                   # Bundled VT323 & IBM Plex Mono .ttf fonts
└── backend/                               # Python 3.12 FastAPI Voice Gateway (44 Python modules)
    ├── Dockerfile
    ├── pyproject.toml
    ├── .env.example
    ├── app/
    │   ├── main.py                        # FastAPI lifespan, container & TelemetryBatcher lifecycle
    │   ├── api/v1/                        # router.py (REST, SSE, WS, Webhook), schemas.py, deps.py
    │   ├── core/                          # config.py, security.py, runtime_bus.py
    │   ├── domain/                        # entities.py, ports.py (hexagonal provider interfaces)
    │   ├── persistence/                   # database.py (async SQLAlchemy models & migrations)
    │   ├── agents/
    │   │   ├── escape_context_agent.py    # Warm-path Tavily + Gemini + Gradium 0ms pre-synth
    │   │   ├── motivation_news_agent.py   # Caller Editor local-news Tavily + Gemini generator
    │   │   └── latency_diagnostician_agent.py # Cold-path ClickHouse bottleneck diagnostician
    │   ├── voice/
    │   │   ├── gateway.py                 # FastAPI WebSocket <-> CallSession bridge
    │   │   ├── session.py                 # Full-duplex live call orchestrator + TTS pre-warm
    │   │   ├── speculative_turn_manager.py# Two-stage Semantic VAD (0.55 / 0.80 / <0.40)
    │   │   ├── chunker.py                 # Adaptive 5-7 word first-chunk sentence splitter
    │   │   ├── pacer.py                   # 20ms monotonic L16 PCM pacer + barge-in clearer
    │   │   ├── voice_profile.py           # 180+ Gradium voice matrix & psycholinguistic engine
    │   │   ├── audio_dynamics.py          # WSOLA, Lombard EQ, pause compression, streaming DSP
    │   │   ├── prompts.py                 # First-person prompts + 5-language 112 safety rules
    │   │   └── clock.py                   # Nanosecond TurnClock span instrumentation
    │   └── providers/
    │       ├── gradium/                   # EU WebSocket ASR (24kHz) & TTS (16kHz/48kHz) client
    │       ├── llm/                       # Google DeepMind google-genai streaming + Interactions
    │       ├── vonage/                    # EU Voice API (RS256) + Verify v2 client
    │       ├── tavily/                    # Persistent HTTP/2 async Search client
    │       ├── clickhouse/                # schema.sql (8 MergeTree tables) + TelemetryBatcher
    │       └── fakes/                     # Key-free local dev & test simulators
    └── tests/                             # 34 automated pytest unit & integration tests
```

---

## Team & Submission Checklist

### Team YingYang *(max. 5 members)*
| Name | Role | GitHub |
| :--- | :--- | :--- |
| **Anıl Öncül** | iOS Architecture, Voice Gateway & Full-Stack Engineering | [@aniloncul](https://github.com/aniloncul) |
| *Teammate 2* | *Design / Frontend / Backend / AI* | *@handle* |
| *Teammate 3* | *Design / Frontend / Backend / AI* | *@handle* |
| *(Add up to 5 members total)* | | |

### Hackathon Submission Checklist
- [x] **Newly created at this hackathon** — Built from scratch during the hackathon weekend (Nov 28–29, 2026)
- [x] **Min. 4 technology partners used** — 6 partners documented & integrated (**Gradium**, **Google DeepMind**, **Vonage**, **Tavily**, **ClickHouse**, **Aikido**)
- [x] **Public GitHub repository with full source code** — `https://github.com/aniloncul/BigTech-Team_YingYang`
- [x] **Comprehensive README** — Setup & installation steps, all APIs/frameworks/tools, architecture & jury technical docs
- [ ] **2-minute video demo (Loom or equivalent)** — Record and paste URL at the top of this README before **SUN 14:00**
- [ ] **Team roster updated** — Fill in teammate names and GitHub handles above

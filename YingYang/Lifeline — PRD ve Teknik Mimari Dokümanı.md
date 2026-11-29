# Lifeline — PRD ve Teknik Mimari Dokümanı

- [x] *Sürüm 1.0 (SOTA Enterprise Architecture) · 28 Kasım 2026 · Çalışma adı: Lifeline · Hedef: Hackathon MVP + Üretime Hazır Enterprise Mimari*

## 0. Orchestrator ve Mühendislik İçin Tek Doğruluk Kaynağı

- **Bağlayıcı Ürün Kararları (v1.0):**
  1. **Tek Çekirdek Senaryo (MVP):** Yalnızca **Kaçış Hattı (Escape Call)**. Alarm/uyandırma ve zamanlanmış tekrar çağrıları `[V2]` kapsamındadır.
  2. **Diller:** Uygulama arayüzü **yalnızca İngilizce**. Sesli ajan **5 Gradium ses dilini** destekler: **İngilizce (`en`), Almanca (`de`), Fransızca (`fr`), Portekizce (`pt`), İspanyolca (`es`)**.
  3. **Coğrafya & PSTN:** Aramalar yalnızca **Almanya (`+49`)** numaralarına yapılır; tüm ses ve API altyapısı AB (`eu` / Frankfurt) pinlenmiştir.
  4. **Kimlik Doğrulama (Personal Team Uyumlu):** *Sign in with Apple* yerine **Google Sign-In (OAuth 2.0 PKCE + `ASWebAuthenticationSession` + Backend ID Token doğrulama)** ve `#if DEBUG` geliştirici hızlı girişi kullanılır. Ücretli Apple Developer Team gerektiren entitlement'lar (APNs / Sign in with Apple) projeye eklenmez; bildirimler `NotificationServiceProtocol` arkasında `UNUserNotificationCenter` + canlı `SSEClient` ile çalışır, üretimde `APNsPushAdapter` takılabilir.
  5. **LLM & Ses Hattı:** Diyalog **Google Gemini** (`google-genai` async streaming, `gemini-2.5-flash-lite` / `gemini-2.5-flash`, `thinking_budget=0` varsayılan) ile üretilir; STT/TTS **Gradium EU WebSocket** (`wss://eu.api.gradium.ai/api/speech/asr` ve `/tts`) üzerinden **sıfır yeniden örnekleme (Zero-Resample 16-bit LE Mono PCM)** ile akar.
  6. **Tavily Ringing-Window Grounding (MVP):** Sınırsız Tavily kredisi, arama gecikmesi ve telefon çalma penceresinde (`5–15 sn`) `EscapeContextAgent` tarafından paralel çalıştırılarak gerçek Alman şehir/ulaşım/hava bağlamıyla hiper-inandırıcı bahane üretir ve açılış sesini önceden sentezler (**0 ms hot-path ek gecikme**).
  7. **ClickHouse Telemetri & Transkript:** Her turun tüm aşama gecikmeleri, `thinking_ms`, `thinking_tokens`, `speculative_saved_ms`, `barge_in_clear_ack_ms` ve kullanım verileri ClickHouse'ta tutulur; transkriptler **açık rızaya bağlı olarak** (`transcript_turns`) saklanır.
  8. **Enterprise Design System:** İlk günden W3C Design Token JSON → kod üretimi (`scripts/generate_tokens.py`) + `AppTheme` protokolü + `ThemeProvider` ile değiştirilebilir kurulur. Marka ve gerçek tasarım sistemi verildiğinde ekran/ViewModel kodunda **0 satır değişiklik** gerekir.

---

## 1. Ürün Özeti

**Lifeline**, kullanıcının **kendi doğrulanmış Alman telefon numarasını (`+49`) gerçek bir PSTN telefon aramasıyla arayan** ve çift yönlü, kesilebilir (barge-in) doğal konuşan bir yapay zekâ kaçış ajanıdır.

Slogan: *"The call that saves your night."* / *"Seni hayatından kurtaran arama."*

### Teknoloji Partnerleri ve Rolleri

| Partner | Kullanılan Katman | MVP Rolü |
| :--- | :--- | :--- |
| **Vonage** | PSTN Voice API (EU) + Verify v2 | `+49` numaraya giden arama, `audio/l16;rate=16000` WSS akışı, `{"action": "clear"}` ile anlık barge-in tampon temizleme, OTP numara doğrulama. |
| **Gradium** | EU WebSocket STT & TTS (`zone=eu`) | 5 dil (`en, de, fr, pt, es`), `step` mesajıyla 80 ms Semantic VAD olasılıkları, `pcm_16000` sıfır dönüşümlü ses akışı, `flush` ile cümle parça sentezi, kelime zaman damgaları. |
| **Google Gemini** | `google-genai` Async Streaming + ADK | Hot path'te `gemini-2.5-flash-lite` (`thinking_budget=0`) ile ultra düşük TTFT; Warm/Cold path'te Google ADK tabanlı ajanlar (`EscapeContextAgent`, `LatencyDiagnosticianAgent`). |
| **Tavily** | HTTP/2 Async Search API | **MVP Warm Path:** Çağrı tetiklendiğinde ve telefon çalarken Almanya yerel ulaşım (DB/S-Bahn), hava ve güncel bağlam aramasıyla inandırıcı açılış bahanesi üretimi. |
| **ClickHouse** | Sütunlu Analitik & Telemetri | Her turun aşama bazlı mikrosaniye span'ları, LLM thinking/token metrikleri, TTS/STT istatistikleri, çağrı özeti ve rızaya bağlı transkriptler. |
| **Aikido** | DevSecOps / CI | Kod, bağımlılık ve gizli anahtar taraması; kritik bulguda PR/deploy bloklama. |

---

## 2. Kapsam ve Güvenlik Politikası

### MVP Hedefleri
- Doğrulanmış kendi Alman (`+49`) numarasına anlık veya gecikmeli (`0 / 30 / 60 / 120 sn`) giden PSTN arama.
- Gradium Semantic VAD + Spekülatif LLM başlatma ile hedef Gateway `voice_to_voice` **p50 ≤ 550 ms, p95 ≤ 1000 ms**.
- **3 Persona × 3 Kaçış Senaryosu × 5 Ses Dili** + Tavily ile gerçek zamanlı yerel bağlam zenginleştirme.
- Barge-in (`{"action": "clear"}` → `websocket:cleared`) ve kelime zaman damgasıyla kesilen transkript kırpma.
- iOS (Swift 6, SwiftUI, Modüler MVVM): Onboarding + Rıza, Google Auth (+ DEBUG DevAuth), `+49` Doğrulama, Home, EscapeCall, ActiveCall (SSE), Personas, CallHistory (ClickHouse analitik & transkript detayı), Settings (Canlı Tema Değiştirici + Design System Catalog + Veri Silme).

### Hedef Dışı & Yasaklar
- Alarm / uyandırma zamanlayıcısı (`[V2]`).
- `+49` dışı numaralar, başkasının numarasını arama (sunucu seviyesinde engelli), caller ID spoofing.
- Gerçek acil servis (112/Polis) taklidi. Kullanıcı gerçek tehlike bildirirse ajan yerel acil numara **112**'yi hatırlatır.

---

## 3. SOTA Hibrit Mimari: Hot Path vs. Warm/Cold Path

Gerçek zamanlı sesli ajanlarda **LangGraph veya ağır orkestratörleri Hot Path'e koymak** durum geçişi ve serileştirme nedeniyle +300–800 ms gecikme ekler. Bu nedenle sistem katmanlara ayrılmıştır:

```
┌─────────────────┐  HTTPS/JSON + SSE   ┌───────────────────────────────────┐
│ iOS (SwiftUI 6  │ ──────────────────▶ │ API Service (FastAPI / Python 3.12│
│ Modular MVVM)   │ ◀── Local Notif ─── │ Auth, Verify, Calls, Insights     │
└─────────────────┘                     └─────────────────┬─────────────────┘
                                                          │
          ┌───────────────────────────────────────────────┼─────────────────┐
          ▼ (Warm Path: 0–15 sn ringing window)           ▼                 ▼
┌───────────────────────────┐                   ┌──────────────────┐ ┌──────────────┐
│ EscapeContextAgent (ADK)  │                   │ RuntimeBus       │ │ Postgres /   │
│ • Parallel Tavily Search  │                   │ (Locks, SSE,     │ │ SQLite (Tx)  │
│ • Grounded Opening Prompt │                   │  Greeting PCM)   │ └──────────────┘
│ • Pre-synth Gradium TTS   │                   └────────┬─────────┘
└─────────────┬─────────────┘                            │
              │ ready PCM (0 ms greeting)                ▼
              └──────────────────────────────▶ ┌────────────────────────────────────┐
                                               │ Voice Gateway (uvloop + TaskGroup) │
┌───────────────┐  WSS L16 16kHz (20ms/640B)   │ • Zero-Resample PCM                │
│ Vonage EU     │ ◀──────────────────────────▶ │ • Gradium EU ASR (80ms step VAD)   │
│ PSTN (+49)    │  {"action":"clear"} barge-in │ • Speculative LLM (0.60 / 0.88)    │
└───────────────┘                              │ • AdaptiveChunker + Gradium TTS    │
                                               │ • TurnClock + MonotonicAudioPacer  │
                                               └─────────────────┬──────────────────┘
                                                                 │ non-blocking batch
                                                                 ▼ (500ms / 1000 rows)
                                               ┌────────────────────────────────────┐
                                               │ ClickHouse Analytics & Transcripts │
                                               │ + LatencyDiagnosticianAgent (Cold) │
                                               └────────────────────────────────────┘
```

### 3.1 Hot Path (Canlı Ses Hattı — `Voice Gateway`)
1. **Zero-Resample PCM:** Vonage (`audio/l16;rate=16000`) ve Gradium (`pcm_16000`) birebir aynı **16-bit Little-Endian Mono PCM** kullanır. 20 ms çerçeve = **640 byte**. Resampling CPU maliyeti **0 ms**.
2. **İki Aşamalı Spekülatif (Eager) LLM Başlatma:**
   - Gradium EU ASR her **80 ms**'de `step` mesajıyla multi-horizon `vad` inaktivite olasılık dizisi döndürür.
   - `inactivity_prob >= 0.60` + kararlı kısmi transkript → `gemini-2.5-flash-lite` akışı spekülatif olarak başlatılır, token'lar tamponlanır (`speculative_triggered=1`).
   - `inactivity_prob >= 0.88` → spekülatif tampon **anında** `AdaptiveSentenceChunker`'a ve Gradium TTS'e boşaltılır (`speculative_used=1`, 150–250 ms tasarruf).
   - Kullanıcı konuşmaya devam ederse (`inactivity_prob < 0.40`) spekülatif task iptal edilir (`speculative_cancelled=1`).
3. **Agresif İlk Parça & `flush`:** `AdaptiveSentenceChunker` ilk konuşma parçasını **5–7 kelimede** (veya ilk noktalama işaretinde) kesip Gradium TTS'e `{"type": "text"}` + `{"type": "flush"}` gönderir.
4. **Vonage Barge-In & Kelime Zaman Damgalı Kırpma:**
   - Ajan konuşurken kullanıcı sesi ≥ 200 ms algılanırsa: LLM ve TTS iptal edilir, Vonage'e `{"action": "clear"}` gönderilir ve `{"event": "websocket:cleared"}` ack süresi (`barge_in_clear_ack_ms`) ölçülür.
   - Ajan transkripti çalınan süre/kelime zaman damgasına göre kırpılır (`interrupted=1`, `played_ratio`).

### 3.2 Warm Path (`EscapeContextAgent` — MVP)
- Çağrı isteği geldiği anda (`delay_seconds` + Vonage çalma süresi boyunca) arka planda çalışır.
- Kullanıcının belirttiği şehir/bağlama göre **Tavily Search** ile güncel yerel haber/ulaşım (S-Bahn/DB)/hava durumu çeker (`max 2.8 sn` bütçe).
- Seçilen persona + dil (`en/de/fr/pt/es`) ile açılış cümlesini üretir ve Gradium TTS ile PCM'e dönüştürüp `RuntimeBus` önbelleğine yazar. Telefon açıldığı milisaniyede açılış sesi **0 ms gecikmeyle** çalmaya başlar.

### 3.3 Cold Path (`LatencyDiagnosticianAgent`)
- ClickHouse'taki `turn_summary`, `llm_requests`, `tts_requests` ve `spans` verilerini analiz ederek en büyük darboğazı (`endpoint` vs `stt` vs `llm_ttft` vs `thinking` vs `tts_ttfb`), spekülatif isabet oranını ve önerilen parametre ayarlarını `/v1/insights/latency` üzerinden sunar.

---

## 4. Gecikme Bütçesi (v1.0 SOTA Hedefleri)

- **Endpointing (Gradium Semantic VAD + Spekülatif Örtüşme):** 80–160 ms efektif
- **STT Finalize:** ≤ 60 ms (akış halinde)
- **LLM TTFT (`gemini-2.5-flash-lite`, `thinking_budget=0`):** 150–260 ms (spekülatif başlangıçla efektif ~0–120 ms)
- **Chunker (5–7 kelime):** 20–60 ms
- **Gradium TTS TTFB (`pcm_16000`):** 50–120 ms
- **Pacer İlk Çerçeve:** ≤ 20 ms
- **Toplam Gateway `voice_to_voice`:** **p50: 420–550 ms · p95 ≤ 950 ms**

---

## 5. ClickHouse Analitik ve Transkript Şeması

Hot path asla bloklanmaz: `TelemetryBatcher` (500 ms veya 1000 satır) `async_insert=1&wait_for_async_insert=0` ile `JSONEachRow` basar. Yerel geliştirmede ClickHouse yoksa fallback JSONL dosyasına yazar.

- `spans`: Mikro-saniye bazlı aşama ölçümleri (`turn.voice_to_voice`, `vad.speculative_wait`, `llm.ttft`, `llm.thinking`, `chunker.first_chunk`, `tts.ttfb`, `barge_in.clear_ack`).
- `turn_summary`: Tur başına özet + `speculative_triggered`, `speculative_used`, `speculative_saved_ms`, `barge_in_clear_ack_ms`, `thinking_ms`, `thinking_tokens`.
- `llm_requests`: `provider`, `model`, `thinking_budget`, `input_tokens`, `cached_input_tokens`, `output_tokens`, `thinking_tokens`, `ttft_ms`, `thinking_ms`, `total_ms`, `finish_reason`, `tool_calls`.
- `tts_requests`: `chunk_idx`, `voice`, `language`, `chars`, `ttfb_ms`, `total_ms`, `audio_ms`.
- `stt_sessions`: `audio_ms`, `first_partial_ms`, `partials`, `finals`, `avg_confidence`, `reconnects`.
- `transcript_turns`: **Yalnızca kullanıcı `transcript_storage` rızası vermişse yazılır** (`ZSTD(3)`, varsayılan 30 gün TTL, `played_ratio`).
- `call_summary`: Çağrı sonunda `finally` bloğunda garanti yazılır (`v2v_p50_ms`, `v2v_p95_ms`, toplam token/düşünme/TTS/PSTN maliyeti).
- `call_events`: Durum geçiş olayları (`scheduled`, `grounding`, `dialing`, `ringing`, `connected`, `ended`).

---

## 6. Modüler Klasör Mimarisi (iOS & Backend)

### 6.1 iOS (Swift 6, `SWIFT_DEFAULT_ACTOR_ISOLATION = MainActor`, Sıfır Üçüncü Parti Bağımlılık)
Tüm `.swift` dosyaları `YingYang/` klasörü altında tutulur; Xcode'un yeni klasör-senkronizasyonlu `project.xcproj` yapısına tam uyumludur. Domain entity'leri, DTO'lar, `Endpoint`'ler ve saf tema yapıları `nonisolated` + `Sendable` işaretlenir.

```
YingYang/
├── App/
│   ├── LifelineApp.swift
│   ├── AppContainer.swift
│   └── AppRouter.swift
├── Core/
│   ├── DesignSystem/
│   │   ├── Theme/               # AppTheme, ThemeProvider
│   │   ├── Generated/           # GeneratedThemes.swift (fileprivate PrimitivePalette)
│   │   ├── Components/          # DSButton, DSCard, StatusPill, PersonaCard, DSTextField, ...
│   │   └── Catalog/             # DesignSystemCatalogView
│   ├── Network/                 # AppEnvironment, Endpoint, APIClient (actor), SSEClient, NetworkError
│   ├── Services/                # GoogleAuthService, NotificationService, HapticsService, LoggerService
│   └── Persistence/             # KeychainStore, UserPreferencesStore
├── Domain/
│   ├── Entities/                # User, GermanPhoneNumber (+49), VoiceLanguage, Persona, EscapeScenario, EscapeCall, PrivacyConsent
│   ├── Repositories/            # Protokoller
│   └── UseCases/
├── Data/
│   ├── Remote/                  # DTOs/, Endpoints/, Mappers/
│   └── Repositories/            # RemoteRepositories + MockSimulationRepositories
└── Features/                    # Her feature: Model / ViewModel / View / Components / Navigation
    ├── Onboarding/
    ├── Auth/
    ├── PhoneVerification/
    ├── Home/
    ├── EscapeCall/
    ├── ActiveCall/
    ├── Personas/
    ├── CallHistory/
    └── Settings/
```

### 6.2 Backend (`backend/`)
```
backend/
├── pyproject.toml
├── .env.example
├── Dockerfile
├── app/
│   ├── main.py
│   ├── api/v1/router.py
│   ├── core/                    # config.py, security.py, runtime_bus.py
│   ├── domain/                  # entities.py, ports.py
│   ├── persistence/             # database.py (SQLAlchemy async)
│   ├── agents/                  # escape_context_agent.py, latency_diagnostician_agent.py
│   ├── voice/                   # clock.py, chunker.py, speculative_turn_manager.py, pacer.py, prompts.py, session.py, gateway.py
│   └── providers/
│       ├── gradium/             # EU WSS STT/TTS client
│       ├── llm/                 # google-genai GeminiProvider
│       ├── vonage/              # EU Voice + Verify v2 client
│       ├── tavily/              # Async HTTP/2 Search client
│       ├── clickhouse/          # schema.sql + TelemetryBatcher
│       └── fakes/               # Test & key-free dev simülatörleri
└── tests/
```

---

## 7. API Sözleşmesi (v1)

- `GET /healthz`
- `POST /v1/auth/google` `{id_token | authorization_code, code_verifier, redirect_uri}` → `{access_token, refresh_token, user}`
- `POST /v1/auth/dev` `{email?, name?}` (yalnızca `DEV_AUTH_ENABLED=true`)
- `POST /v1/phone/verify/start` `{e164}` (strict `+49` validation)
- `POST /v1/phone/verify/check` `{request_id, code}`
- `GET /v1/personas` · `GET /v1/scenarios`
- `POST /v1/calls/escape` `{persona_id, scenario_id, language, delay_seconds, city?, context?}`
- `POST /v1/calls/{id}/cancel`
- `GET /v1/calls` · `GET /v1/calls/{id}` · `GET /v1/calls/{id}/transcript`
- `GET /v1/calls/{id}/events` (SSE)
- `PUT /v1/me/consents` `{type, granted}` · `DELETE /v1/me`
- `GET /v1/insights/latency`
- `POST /webhooks/vonage/event` · `WSS /v1/voice/ws/{call_id}`

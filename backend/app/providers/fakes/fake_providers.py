from __future__ import annotations

import asyncio
import math
import struct
import uuid
from collections.abc import AsyncIterator
from typing import Any

from app.core.security import validate_e164, validate_german_e164
from app.domain.entities import VoiceLanguage
from app.domain.ports import (
    LLMStreamChunk,
    LLMStreamProvider,
    LLMUsageSnapshot,
    OutboundCallResult,
    SearchGroundingProvider,
    SearchResult,
    SpeechProvider,
    STTEvent,
    STTStreamSession,
    TelephonyProvider,
    TTSAudioChunk,
    TTSStreamSession,
    VerificationCheckResult,
    VerificationStartResult,
    WordTimestamp,
)


def generate_pcm_tone(duration_ms: float, sample_rate: int = 16000, freq_hz: float = 220.0) -> bytes:
    """Generate deterministic L16 mono PCM frames."""
    num_samples = max(1, int(sample_rate * (duration_ms / 1000.0)))
    samples = [
        int(1800 * math.sin(2.0 * math.pi * freq_hz * i / sample_rate))
        for i in range(num_samples)
    ]
    return struct.pack(f"<{num_samples}h", *samples)


class FakeSTTStream(STTStreamSession):
    """Deterministic STT stream supporting scripted events and basic PCM speech-burst detection."""

    def __init__(self, language: VoiceLanguage, sample_rate: int = 16000) -> None:
        self.language = language
        self.sample_rate = sample_rate
        self.received_chunks: list[bytes] = []
        self._events: asyncio.Queue[STTEvent | None] = asyncio.Queue()
        self._closed = False
        self._speech_frames = 0
        self._silence_frames = 0
        self._utterance_idx = 0

    async def push_event(self, event: STTEvent) -> None:
        """Allow deterministic tests to inject exact VAD / partial / final STT events."""
        await self._events.put(event)

    async def send_audio(self, pcm_chunk: bytes) -> None:
        if self._closed or not pcm_chunk:
            return
        self.received_chunks.append(pcm_chunk)
        # Heuristic speech vs silence detection for end-to-end PCM tests.
        is_voiced = any(b != 0 for b in pcm_chunk[:64])
        if is_voiced:
            self._speech_frames += 1
            self._silence_frames = 0
            if self._speech_frames == 2:
                phrase = self._canned_user_phrase(self._utterance_idx)
                await self._events.put(
                    STTEvent(
                        kind="partial",
                        text=phrase,
                        inactivity_prob=0.10,
                        raw={"speech_detected": True},
                    )
                )
        elif self._speech_frames >= 2:
            self._silence_frames += 1
            if self._silence_frames == 1:
                await self._events.put(
                    STTEvent(kind="vad", inactivity_prob=0.65, raw={"step_idx": 1})
                )
            elif self._silence_frames == 2:
                await self._events.put(
                    STTEvent(kind="vad", inactivity_prob=0.92, raw={"step_idx": 2})
                )
                phrase = self._canned_user_phrase(self._utterance_idx)
                self._utterance_idx += 1
                self._speech_frames = 0
                self._silence_frames = 0
                await self._events.put(STTEvent(kind="final", text=phrase))

    def _canned_user_phrase(self, idx: int) -> str:
        if self.language == VoiceLanguage.DE:
            return "Ja klar, ich gehe sofort raus." if idx == 0 else "Danke, tschüss!"
        return "Yes sure, I am stepping out now." if idx == 0 else "Thanks, goodbye!"

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        await self._events.put(None)

    async def events(self) -> AsyncIterator[STTEvent]:
        while True:
            ev = await self._events.get()
            if ev is None:
                break
            yield ev


class FakeTTSStream(TTSStreamSession):
    """Deterministic streaming TTS producing L16 PCM frames & word timestamps."""

    def __init__(
        self,
        language: VoiceLanguage,
        voice_id: str,
        sample_rate: int = 16000,
        json_config: dict[str, Any] | None = None,
        model_name: str | None = None,
    ) -> None:
        self.language = language
        self.voice_id = voice_id
        self.sample_rate = sample_rate
        self.json_config: dict[str, Any] = dict(json_config) if json_config else {}
        self.model_name = model_name
        self.sent_texts: list[str] = []
        self.flushed_count: int = 0
        self._chunks: asyncio.Queue[TTSAudioChunk | None] = asyncio.Queue()
        self._pending_texts: list[str] = []
        self._elapsed_ms = 0.0
        self._closed = False

    async def send_text(self, text: str) -> None:
        if self._closed or not text.strip():
            return
        self.sent_texts.append(text)
        self._pending_texts.append(text)

    async def flush(self) -> None:
        if self._closed:
            return
        self.flushed_count += 1
        await self._emit_pending()

    async def end_stream(self) -> None:
        if self._closed:
            return
        await self._emit_pending()
        await self._chunks.put(
            TTSAudioChunk(pcm_bytes=b"", sample_rate=self.sample_rate, is_final=True)
        )
        await self._chunks.put(None)

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        await self._chunks.put(None)

    async def audio_chunks(self) -> AsyncIterator[TTSAudioChunk]:
        while True:
            item = await self._chunks.get()
            if item is None:
                break
            yield item

    async def _emit_pending(self) -> None:
        if not self._pending_texts:
            return
        combined = " ".join(self._pending_texts).strip()
        self._pending_texts.clear()
        words = combined.split()
        timestamps: list[WordTimestamp] = []
        ms_per_word = 120.0
        for w in words:
            timestamps.append(
                WordTimestamp(
                    word=w,
                    start_ms=self._elapsed_ms,
                    end_ms=self._elapsed_ms + ms_per_word,
                )
            )
            self._elapsed_ms += ms_per_word
        duration_ms = max(120.0, len(words) * ms_per_word)
        pcm = generate_pcm_tone(duration_ms=duration_ms, sample_rate=self.sample_rate)
        await self._chunks.put(
            TTSAudioChunk(
                pcm_bytes=pcm,
                sample_rate=self.sample_rate,
                word_timestamps=timestamps,
            )
        )


class FakeSpeechProvider(SpeechProvider):
    """Deterministic fake SpeechProvider returning inspectable STT/TTS streams."""

    def __init__(self) -> None:
        self.last_stt_stream: FakeSTTStream | None = None
        self.tts_streams: list[FakeTTSStream] = []
        self.synthesize_calls: list[dict[str, Any]] = []

    async def open_stt_stream(
        self, language: VoiceLanguage, sample_rate: int = 16000
    ) -> FakeSTTStream:
        stream = FakeSTTStream(language=language, sample_rate=sample_rate)
        self.last_stt_stream = stream
        return stream

    async def open_tts_stream(
        self,
        language: VoiceLanguage,
        voice_id: str,
        sample_rate: int = 16000,
        json_config: dict[str, Any] | None = None,
        model_name: str | None = None,
    ) -> FakeTTSStream:
        stream = FakeTTSStream(
            language=language,
            voice_id=voice_id,
            sample_rate=sample_rate,
            json_config=json_config,
            model_name=model_name,
        )
        self.tts_streams.append(stream)
        return stream

    async def synthesize_once(
        self,
        text: str,
        language: VoiceLanguage,
        voice_id: str,
        sample_rate: int = 16000,
        json_config: dict[str, Any] | None = None,
        model_name: str | None = None,
    ) -> bytes:
        self.synthesize_calls.append(
            {
                "text": text,
                "language": language,
                "voice_id": voice_id,
                "sample_rate": sample_rate,
                "json_config": dict(json_config) if json_config else {},
                "model_name": model_name,
            }
        )
        words = max(1, len(text.split()))
        return generate_pcm_tone(duration_ms=words * 100.0, sample_rate=sample_rate)


class FakeLLMStreamProvider(LLMStreamProvider):
    """Deterministic multilingual streaming LLM with `end_call` tool support."""

    _REPLIES: dict[str, tuple[str, str]] = {
        "en": (
            "Perfect, grab your coat and head toward the lobby now, okay?",
            "Great, I am right at the door so see you in a second.",
        ),
        "de": (
            "Super, nimm kurz deine Jacke und komm jetzt direkt nach draußen, okay?",
            "Alles klar, bis gleich vor der Tür!",
        ),
        "fr": (
            "Parfait, prends ton manteau et sors tout de suite, d'accord ?",
            "Super, je t'attends devant la porte à tout de suite !",
        ),
        "pt": (
            "Perfeito, pega seu casaco e sai agora mesmo, tudo bem?",
            "Ótimo, estou te esperando na porta até já!",
        ),
        "es": (
            "Perfecto, coge tu abrigo y sal ahora mismo, ¿vale?",
            "Genial, te espero en la puerta ¡hasta ahora!",
        ),
    }

    async def stream_reply(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
        model: str,
        thinking_budget: int = 0,
        enable_end_call_tool: bool = True,
    ) -> AsyncIterator[LLMStreamChunk]:
        lang = "en"
        for code, marker in (
            ("de", "auf Deutsch"),
            ("fr", "en français"),
            ("pt", "em português"),
            ("es", "en español"),
        ):
            if marker in system_prompt:
                lang = code
                break

        last_user = ""
        for msg in reversed(messages):
            if msg.get("role") == "user":
                last_user = msg.get("content", "").lower()
                break

        should_end = enable_end_call_tool and any(
            kw in last_user
            for kw in ("bye", "goodbye", "tschüss", "auf wiederhören", "danke", "merci", "tchau", "adiós")
        )
        follow_up, farewell = self._REPLIES.get(lang, self._REPLIES["en"])
        reply_text = farewell if should_end else follow_up

        words = reply_text.split(" ")
        for idx, word in enumerate(words):
            suffix = " " if idx < len(words) - 1 else ""
            yield LLMStreamChunk(text_delta=word + suffix)
            await asyncio.sleep(0.002)

        if should_end:
            yield LLMStreamChunk(
                tool_call_name="end_call",
                tool_call_args={"reason": "user_escaped"},
            )

        yield LLMStreamChunk(
            is_final=True,
            usage=LLMUsageSnapshot(
                input_tokens=140,
                cached_tokens=40,
                output_tokens=len(words),
                thoughts_tokens=0 if thinking_budget == 0 else 12,
                thinking_ms=0.0 if thinking_budget == 0 else 8.5,
            ),
        )

    async def generate_preview_script(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        model: str,
    ) -> str:
        _ = model
        lower_sys = system_prompt.lower()
        lower_usr = user_prompt.lower()
        if "german" in lower_sys:
            if "panicked" in lower_usr or "frantic" in lower_usr:
                return "Oh Gott, endlich gehst du ran — hier ist gerade etwas passiert, komm sofort raus!"
            if "worried" in lower_usr:
                return "Hey... tut mir leid zu stören, ich mache mir wirklich Sorgen — kannst du kurz rauskommen?"
            return "Hey, sorry für die Störung — ich stehe schon unten, kannst du kurz rausgehen?"
        if "panicked" in lower_usr:
            return "Oh my god, pick up — something just happened outside, get out here right now!"
        if "frantic" in lower_usr:
            return "Drop everything right now! Everything is falling apart here and I need you outside!"
        if "rushed" in lower_usr:
            return "Hey, quick — I'm right downstairs and only have two minutes, step out now!"
        if "worried" in lower_usr:
            return "Hey... sorry to interrupt, I'm honestly worried — could you step outside for a minute?"
        return "Sorry to interrupt — something urgent just came up, can you step outside right now?"

    async def generate_motivation_suggestion(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        model: str,
    ) -> str:
        import json
        import re

        _ = (system_prompt, model)
        lower_usr = user_prompt.lower()
        has_news_block = "local_news_candidates" in lower_usr
        avoid_section = ""
        if "rejected these motivations" in lower_usr:
            avoid_section = lower_usr.split("rejected these motivations", 1)[1]

        if has_news_block:
            # Parse `[idx]... title — snippet` items and pick an emotion-compatible unused headline.
            emotion_keywords: dict[str, tuple[str, ...]] = {
                "panicked": ("fire", "brand", "storm", "unwetter", "flood", "evacuation", "outage", "stromausfall", "gas", "sperrung", "störung"),
                "rushed": ("transit", "s-bahn", "u-bahn", "rail", "strike", "streik", "traffic", "verkehr", "sperrung", "störung", "delay", "airport"),
                "frantic": ("shutdown", "strike", "streik", "storm", "unwetter", "outage", "sperrung", "störung", "chaos", "evacuation"),
                "urgent": ("strike", "streik", "outage", "closure", "sperrung", "störung", "airport", "transit", "rail", "verkehr"),
                "worried": ("storm", "unwetter", "fire", "brand", "cordon", "sperrung", "störung", "outage", "ice", "glätte", "polizei"),
            }
            emotion = "urgent"
            for key in emotion_keywords:
                if f"voice emotion ({key})" in lower_usr:
                    emotion = key
                    break

            news_lines = re.findall(r"^\[(\d+)\](?:\s+\[[^\]]+\])?\s+(.+?)\s+—\s+(.+)$", user_prompt, re.MULTILINE)
            for idx_str, title, snippet in news_lines:
                combined = f"{title} {snippet}".lower()
                if any(kw in combined for kw in emotion_keywords[emotion]):
                    clean_title = title.strip().rstrip(".!?")
                    if emotion in ("panicked", "frantic"):
                        mot = f"Everything is backed up because of {clean_title} — step outside right now, I need your help!"
                    elif emotion == "rushed":
                        mot = f"Caught in the mess from {clean_title} and running out of time — come outside for two minutes!"
                    elif emotion == "worried":
                        mot = f"Just saw the news about {clean_title} and I'm really worried — can you step outside so we talk?"
                    else:
                        mot = f"Our schedule just got hit by {clean_title} — step outside for a quick call right now."
                    if mot.lower() not in avoid_section and clean_title.lower() not in avoid_section:
                        return json.dumps(
                            {"use_news": True, "news_index": int(idx_str), "motivation": mot},
                            ensure_ascii=False,
                        )

        candidates = [
            "Locked myself out in the rain with groceries — need the spare key outside right now",
            "Client presentation just broke ten minutes before the call — step out so we can fix it",
            "Courier is double-parked downstairs with your registered parcel — five minutes to sign",
            "My car battery just died two blocks away — come step outside and give me a quick jump",
        ]
        if "50s" in lower_usr or "60s" in lower_usr:
            candidates = [
                "Dog got into the pantry and knocked over the counter — come over right now",
                "Plumber arrived two hours early and needs you to unlock the side gate immediately",
                "Locked myself out on the porch without my house keys — please come right away",
            ]
        elif "40s" in lower_usr:
            candidates = [
                "Executive deck broke right before the board sync — step outside for a two-minute call",
                "Building security flagged an issue with your parked car — come down immediately",
                "Contractor is waiting at the front gate and leaves in five minutes without your sign-off",
            ]
        elif "20s" in lower_usr:
            candidates = [
                "Locked myself out in pajamas with melting groceries — come let me in right now",
                "My car stalled two blocks away in the rain — need you outside right now",
                "Smoke alarm won't stop blaring from burnt dinner and the landlord is walking up — help",
            ]

        picked = candidates[0]
        for item in candidates:
            if item.lower() not in lower_usr:
                picked = item
                break
        if has_news_block:
            return json.dumps(
                {"use_news": False, "news_index": None, "motivation": picked},
                ensure_ascii=False,
            )
        return picked


class FakeTelephonyProvider(TelephonyProvider):
    """Deterministic fake Vonage provider enforcing strict +49 E.164 rules."""

    def __init__(self, accepted_code: str = "123456") -> None:
        self.accepted_code = accepted_code
        self.pending_verifications: dict[str, str] = {}
        self.outbound_calls: list[dict[str, str]] = []
        self.hung_up_uuids: list[str] = []

    async def create_outbound_call(
        self,
        to_e164: str,
        ncco_ws_url: str,
        event_url: str,
        call_id: str,
    ) -> OutboundCallResult:
        validated = validate_e164(to_e164)
        vonage_uuid = f"fake-vonage-{uuid.uuid4().hex[:12]}"
        self.outbound_calls.append(
            {
                "call_id": call_id,
                "to_e164": validated,
                "ncco_ws_url": ncco_ws_url,
                "event_url": event_url,
                "vonage_uuid": vonage_uuid,
            }
        )
        return OutboundCallResult(vonage_uuid=vonage_uuid, status="started")

    async def hangup_call(self, vonage_uuid: str) -> None:
        self.hung_up_uuids.append(vonage_uuid)

    async def start_phone_verification(
        self, to_e164: str, brand: str = "Lifeline"
    ) -> VerificationStartResult:
        validated = validate_german_e164(to_e164)
        req_id = f"fake-verify-{uuid.uuid4().hex[:10]}"
        self.pending_verifications[req_id] = validated
        return VerificationStartResult(request_id=req_id, status="pending")

    async def check_phone_verification(
        self, request_id: str, code: str
    ) -> VerificationCheckResult:
        if request_id not in self.pending_verifications:
            return VerificationCheckResult(verified=False, status="not_found")
        if code.strip() == self.accepted_code:
            self.pending_verifications.pop(request_id, None)
            return VerificationCheckResult(verified=True, status="completed")
        return VerificationCheckResult(verified=False, status="rejected")


class FakeSearchGroundingProvider(SearchGroundingProvider):
    """Deterministic fake Tavily search grounding provider for German cities."""

    async def search(
        self,
        query: str,
        max_results: int = 3,
        search_depth: str = "basic",
        *,
        topic: str | None = None,
        time_range: str | None = None,
        country: str | None = None,
        include_domains: list[str] | None = None,
        exclude_domains: list[str] | None = None,
        include_published_date: bool = False,
        filter_by_published_date: bool = False,
    ) -> list[SearchResult]:
        _ = (search_depth, topic, time_range, country, include_domains, exclude_domains, filter_by_published_date)
        city = query.split()[0] if query.strip() else "Berlin"
        pub_date = "Sat, 28 Nov 2026 18:00:00 GMT" if include_published_date else ""
        results = [
            SearchResult(
                title=f"{city} S-Bahn & Transit Disruption",
                url=f"https://example.de/transit/{city.lower()}",
                content=f"Signalstörung im Zentrum von {city}, Ersatzverkehr auf der Hauptlinie.",
                score=0.92,
                published_date=pub_date,
            ),
            SearchResult(
                title=f"{city} Road Closure Near Hauptbahnhof",
                url=f"https://example.de/city/{city.lower()}",
                content=f"Kurzfristige Sperrung nahe Hauptbahnhof {city} gemeldet.",
                score=0.81,
                published_date=pub_date,
            ),
        ]
        return results[:max_results]

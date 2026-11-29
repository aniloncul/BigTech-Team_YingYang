from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass

from app.core.runtime_bus import GreetingArtifact, InMemoryRuntimeBus
from app.domain.entities import CallEventMetric, EscapeScenario, Persona, VoiceLanguage
from app.domain.ports import (
    LLMStreamProvider,
    SearchGroundingProvider,
    SearchResult,
    SpeechProvider,
    TelemetrySink,
)
from app.persistence.database import resolve_voice_id
from app.voice.audio_dynamics import process_utterance_pcm
from app.voice.prompts import (
    build_opening_greeting,
    build_opening_greeting_prompt,
    extract_clean_motivation,
)
from app.voice.voice_profile import (
    apply_gradium_prosody,
    resolve_persona_tts_config,
    resolve_persona_tts_model,
    sanitize_spoken_script,
)

logger = logging.getLogger("uvicorn.error")


@dataclass(slots=True)
class GroundedEscapeContext:
    """Result of warm-path Tavily grounding + greeting PCM pre-synthesis."""

    alibi_text: str
    greeting_text: str
    sources: list[str]
    grounding_ms: float
    tts_presynth_ms: float
    timed_out: bool = False


class EscapeContextAgent:
    """Warm-path agent triggered during delay/ringing window to prepare a 0 ms greeting."""

    def __init__(
        self,
        search_provider: SearchGroundingProvider,
        speech_provider: SpeechProvider,
        runtime_bus: InMemoryRuntimeBus,
        telemetry: TelemetrySink,
        *,
        llm_provider: LLMStreamProvider | None = None,
        gemini_model: str = "gemini-3.5-flash-lite",
        grounding_timeout_seconds: float = 2.8,
        sample_rate: int = 16000,
        greeting_ttl_seconds: float = 120.0,
    ) -> None:
        self.search_provider = search_provider
        self.speech_provider = speech_provider
        self.runtime_bus = runtime_bus
        self.telemetry = telemetry
        self.llm_provider = llm_provider
        self.gemini_model = gemini_model
        self.grounding_timeout_seconds = grounding_timeout_seconds
        self.sample_rate = sample_rate
        self.greeting_ttl_seconds = greeting_ttl_seconds

    async def prepare_call_context(
        self,
        *,
        call_id: str,
        user_hash: str,
        persona: Persona,
        scenario: EscapeScenario,
        language: VoiceLanguage,
        city: str,
        custom_context: str = "",
        web_grounding_enabled: bool = True,
        telemetry_enabled: bool = True,
    ) -> GroundedEscapeContext:
        """Prepare persona-authentic opening greeting (via Gemini) and pre-synthesize PCM."""
        ground_start_ns = time.monotonic_ns()
        timed_out = False
        results: list[SearchResult] = []
        has_custom_motivation = bool(extract_clean_motivation(custom_context))

        # Only run Tavily city-transit grounding when there is NO explicit custom caller motivation.
        if web_grounding_enabled and not has_custom_motivation:
            queries = self._build_queries(scenario.slug, city, custom_context)
            try:
                batches = await asyncio.wait_for(
                    asyncio.gather(
                        *(
                            self.search_provider.search(q, max_results=2, search_depth="basic")
                            for q in queries
                        ),
                        return_exceptions=True,
                    ),
                    timeout=self.grounding_timeout_seconds,
                )
                for batch in batches:
                    if isinstance(batch, list):
                        results.extend(batch)
            except TimeoutError:
                timed_out = True

        grounding_ms = round((time.monotonic_ns() - ground_start_ns) / 1_000_000.0, 3)

        alibi_text = self._synthesize_alibi(
            scenario=scenario,
            language=language,
            city=city,
            custom_context=custom_context,
            results=results,
        )
        greeting_text = await self._generate_in_character_opening(
            persona=persona,
            language=language,
            situation=alibi_text,
        )

        tts_start_ns = time.monotonic_ns()
        voice_id = resolve_voice_id(persona, language)
        tts_json_config = resolve_persona_tts_config(
            persona, language, sample_rate=self.sample_rate
        )
        tts_model_name = resolve_persona_tts_model(persona)
        voice_emotion = persona.voice_style or persona.default_tone or "URGENT"
        tts_greeting = apply_gradium_prosody(
            greeting_text,
            voice=voice_emotion,
            age=persona.age,
            language=language,
        )
        pcm_bytes = await self.speech_provider.synthesize_once(
            text=tts_greeting,
            language=language,
            voice_id=voice_id,
            sample_rate=self.sample_rate,
            json_config=tts_json_config,
            model_name=tts_model_name,
        )
        pcm_bytes = process_utterance_pcm(
            pcm_bytes,
            sample_rate=self.sample_rate,
            voice=voice_emotion,
            age=persona.age,
        )
        tts_presynth_ms = round((time.monotonic_ns() - tts_start_ns) / 1_000_000.0, 3)

        self.runtime_bus.store_greeting(
            call_id,
            GreetingArtifact(
                pcm_bytes=pcm_bytes,
                sample_rate=self.sample_rate,
                greeting_text=greeting_text,
                alibi_context=alibi_text,
                ttl_seconds=self.greeting_ttl_seconds,
            ),
        )

        sources = [r.url for r in results if r.url][:4]
        self.runtime_bus.publish_event(
            call_id,
            "call.grounded",
            {
                "call_id": call_id,
                "city": city,
                "alibi_text": alibi_text,
                "grounding_ms": grounding_ms,
                "tts_presynth_ms": tts_presynth_ms,
                "timed_out": timed_out,
            },
        )
        if telemetry_enabled:
            from dataclasses import asdict

            self.telemetry.emit(
                "call_events",
                asdict(
                    CallEventMetric.from_dict(
                        call_id,
                        user_hash,
                        "warm_path.grounded",
                        {
                            "grounding_ms": grounding_ms,
                            "tts_presynth_ms": tts_presynth_ms,
                            "results_count": len(results),
                            "timed_out": timed_out,
                        },
                    )
                ),
            )

        return GroundedEscapeContext(
            alibi_text=alibi_text,
            greeting_text=greeting_text,
            sources=sources,
            grounding_ms=grounding_ms,
            tts_presynth_ms=tts_presynth_ms,
            timed_out=timed_out,
        )

    def _build_queries(self, scenario_slug: str, city: str, custom_context: str) -> list[str]:
        clean_city = city.strip() or "Berlin"
        queries = [
            f"{clean_city} ÖPNV S-Bahn U-Bahn Störung aktuell",
            f"{clean_city} Verkehr Wetter Warnung heute",
        ]
        if scenario_slug == "bad_date":
            queries.append(f"{clean_city} Schlüsseldienst Notdienst Wartezeit")
        elif custom_context.strip():
            queries.append(f"{clean_city} {custom_context.strip()[:80]}")
        return queries

    async def _generate_in_character_opening(
        self,
        *,
        persona: Persona,
        language: VoiceLanguage,
        situation: str,
    ) -> str:
        """Use Gemini to speak the opening phone line directly in-character in first person."""
        if self.llm_provider is not None:
            sys_prompt, usr_prompt = build_opening_greeting_prompt(
                persona=persona,
                language=language,
                situation=situation,
            )
            try:
                raw = await asyncio.wait_for(
                    self.llm_provider.generate_preview_script(
                        system_prompt=sys_prompt,
                        user_prompt=usr_prompt,
                        model=self.gemini_model,
                    ),
                    timeout=2.5,
                )
                cleaned = sanitize_spoken_script(raw)
                if cleaned:
                    return cleaned
            except Exception as exc:
                logger.warning("Gemini opening greeting failed, falling back to clean template: %s", exc)
        return build_opening_greeting(language, situation)

    def _synthesize_alibi(
        self,
        *,
        scenario: EscapeScenario,
        language: VoiceLanguage,
        city: str,
        custom_context: str,
        results: list[SearchResult],
    ) -> str:
        clean_custom = extract_clean_motivation(custom_context)
        if clean_custom:
            return clean_custom[:240]
        fallback = scenario.default_alibi_prompts.get(
            language.value, scenario.default_alibi_prompts["en"]
        )
        if not results:
            return fallback

        top = results[0]
        snippet = " ".join(top.content.strip().split())
        if len(snippet) > 110:
            snippet = snippet[:107].rstrip() + "..."
        if not snippet:
            return fallback

        if language == VoiceLanguage.DE:
            return f"In {city} gibt es gerade eine akute Störung ({snippet}) und ich brauche dich kurz."
        if language == VoiceLanguage.FR:
            return f"Il y a un incident urgent à {city} ({snippet}) et j'ai besoin de toi."
        if language == VoiceLanguage.PT:
            return f"Há um imprevisto urgente em {city} ({snippet}) e preciso de você."
        if language == VoiceLanguage.ES:
            return f"Hay una incidencia urgente en {city} ({snippet}) y te necesito un momento."
        return f"There's an urgent disruption in {city} ({snippet}) and I need you for a minute."

from __future__ import annotations

import asyncio
import inspect
import logging
import time
import uuid
from dataclasses import asdict, dataclass

from app.domain.entities import CallEventMetric, VoiceLanguage
from app.domain.ports import LLMStreamProvider, SearchGroundingProvider, SearchResult, TelemetrySink
from app.voice.voice_profile import (
    build_motivation_suggestion_prompt,
    fallback_motivation_suggestion,
    normalize_voice_emotion,
    parse_motivation_suggestion_response,
)

logger = logging.getLogger("uvicorn.error")

_SOCIAL_EXCLUDED_DOMAINS: list[str] = [
    "instagram.com",
    "facebook.com",
    "threads.com",
    "tiktok.com",
    "x.com",
    "twitter.com",
]

# Full country names supported by Tavily's `country` boost (general topic + basic/advanced depth).
_CITY_COUNTRY_MAP: dict[str, tuple[str, str]] = {
    # city_lower -> (tavily_country, local_query_template)
    "berlin": ("Germany", "{city} Nachrichten heute aktuell"),
    "munich": ("Germany", "{city} Nachrichten heute aktuell"),
    "münchen": ("Germany", "{city} Nachrichten heute aktuell"),
    "hamburg": ("Germany", "{city} Nachrichten heute aktuell"),
    "cologne": ("Germany", "{city} Nachrichten heute aktuell"),
    "köln": ("Germany", "{city} Nachrichten heute aktuell"),
    "frankfurt": ("Germany", "{city} Nachrichten heute aktuell"),
    "stuttgart": ("Germany", "{city} Nachrichten heute aktuell"),
    "düsseldorf": ("Germany", "{city} Nachrichten heute aktuell"),
    "dusseldorf": ("Germany", "{city} Nachrichten heute aktuell"),
    "leipzig": ("Germany", "{city} Nachrichten heute aktuell"),
    "dresden": ("Germany", "{city} Nachrichten heute aktuell"),
    "vienna": ("Austria", "{city} Nachrichten heute aktuell"),
    "wien": ("Austria", "{city} Nachrichten heute aktuell"),
    "zurich": ("Switzerland", "{city} Nachrichten heute aktuell"),
    "zürich": ("Switzerland", "{city} Nachrichten heute aktuell"),
    "istanbul": ("Turkey", "{city} son dakika haberler bugün"),
    "ankara": ("Turkey", "{city} son dakika haberler bugün"),
    "izmir": ("Turkey", "{city} son dakika haberler bugün"),
    "paris": ("France", "{city} actualités aujourd'hui"),
    "lyon": ("France", "{city} actualités aujourd'hui"),
    "madrid": ("Spain", "{city} noticias hoy"),
    "barcelona": ("Spain", "{city} noticias hoy"),
    "lisbon": ("Portugal", "{city} notícias hoje"),
    "lisboa": ("Portugal", "{city} notícias hoje"),
    "porto": ("Portugal", "{city} notícias hoje"),
    "london": ("United Kingdom", "{city} local news today"),
    "manchester": ("United Kingdom", "{city} local news today"),
    "new york": ("United States", "{city} local news today"),
    "los angeles": ("United States", "{city} local news today"),
    "san francisco": ("United States", "{city} local news today"),
    "chicago": ("United States", "{city} local news today"),
}

_LANGUAGE_LOCAL_QUERY_TEMPLATE: dict[str, str] = {
    "de": "{city} Nachrichten heute aktuell",
    "fr": "{city} actualités aujourd'hui",
    "es": "{city} noticias hoy",
    "pt": "{city} notícias hoje",
    "en": "{city} local news today",
}

_CITY_ALIASES: dict[str, tuple[str, ...]] = {
    "munich": ("munich", "münchen", "muenchen"),
    "münchen": ("münchen", "munich", "muenchen"),
    "cologne": ("cologne", "köln", "koeln"),
    "köln": ("köln", "cologne", "koeln"),
    "düsseldorf": ("düsseldorf", "dusseldorf", "duesseldorf"),
    "dusseldorf": ("dusseldorf", "düsseldorf", "duesseldorf"),
    "vienna": ("vienna", "wien"),
    "wien": ("wien", "vienna"),
    "zurich": ("zurich", "zürich", "zuerich"),
    "zürich": ("zürich", "zurich", "zuerich"),
    "lisbon": ("lisbon", "lisboa"),
    "lisboa": ("lisboa", "lisbon"),
    "istanbul": ("istanbul", "i̇stanbul"),
}


# Short-TTL in-memory cache keyed by (provider_id, city_lower, language) so rapid regenerations stay fast.
_NEWS_CACHE: dict[tuple[int, str, str], tuple[float, list[SearchResult]]] = {}


def clear_motivation_news_cache() -> None:
    """Clear cached local news entries (useful in tests)."""
    _NEWS_CACHE.clear()


@dataclass(slots=True)
class MotivationSuggestionOutcome:
    """Result of Tavily local-news scan + emotion-matched Gemini motivation generation."""

    motivation: str
    source: str
    used_local_news: bool = False
    news_headline: str | None = None
    news_url: str | None = None
    city: str | None = None
    news_candidates_count: int = 0
    grounding_ms: float = 0.0
    timed_out: bool = False


class MotivationNewsAgent:
    """Scans local major news via Tavily and asks Gemini to weave an emotion-compatible headline."""

    def __init__(
        self,
        *,
        search_provider: SearchGroundingProvider,
        llm_provider: LLMStreamProvider,
        telemetry: TelemetrySink | None = None,
        gemini_model: str = "gemini-3.5-flash-lite",
        news_timeout_seconds: float = 3.0,
        llm_timeout_seconds: float = 4.5,
        news_cache_ttl_seconds: float = 180.0,
    ) -> None:
        self.search_provider = search_provider
        self.llm_provider = llm_provider
        self.telemetry = telemetry
        self.gemini_model = gemini_model
        self.news_timeout_seconds = news_timeout_seconds
        self.llm_timeout_seconds = llm_timeout_seconds
        self.news_cache_ttl_seconds = news_cache_ttl_seconds

    async def suggest(
        self,
        *,
        gender: str,
        age: str,
        voice: str,
        language: VoiceLanguage = VoiceLanguage.EN,
        caller_name: str | None = None,
        previous_motivations: list[str] | None = None,
        city: str | None = "Berlin",
        include_local_news: bool = True,
        web_grounding_enabled: bool = True,
        user_hash: str = "",
        telemetry_enabled: bool = True,
    ) -> MotivationSuggestionOutcome:
        clean_city = (city or "Berlin").strip() or "Berlin"
        emotion = normalize_voice_emotion(voice)

        news_items: list[SearchResult] = []
        grounding_ms = 0.0
        news_timed_out = False

        if include_local_news and web_grounding_enabled:
            news_items, grounding_ms, news_timed_out = await self._fetch_local_major_news(
                city=clean_city,
                language=language,
            )

        system_prompt, user_prompt = build_motivation_suggestion_prompt(
            gender=gender,
            age=age,
            voice=voice,
            language=language,
            caller_name=caller_name,
            previous_motivations=previous_motivations,
            city=clean_city,
            local_news=news_items if news_items else None,
        )

        source = "gemini"
        suggestion = ""
        used_local_news = False
        matched_news: SearchResult | None = None

        try:
            raw = await asyncio.wait_for(
                self.llm_provider.generate_motivation_suggestion(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    model=self.gemini_model,
                ),
                timeout=self.llm_timeout_seconds,
            )
            suggestion, used_local_news, matched_news = parse_motivation_suggestion_response(
                raw,
                local_news=news_items,
            )
        except Exception as exc:
            logger.warning("Gemini motivation suggestion fell back to catalog pool: %s", exc)

        if not suggestion:
            source = "fallback"
            used_local_news = False
            matched_news = None
            suggestion = fallback_motivation_suggestion(
                gender=gender,
                age=age,
                voice=voice,
                previous_motivations=previous_motivations,
            )

        headline = matched_news.title.strip() if (used_local_news and matched_news and matched_news.title) else None
        news_url = matched_news.url.strip() if (used_local_news and matched_news and matched_news.url) else None

        logger.info(
            "Motivation suggested (city=%s, emotion=%s, source=%s, news_candidates=%d, used_local_news=%s, grounding_ms=%.1f, headline=%r)",
            clean_city,
            emotion,
            source,
            len(news_items),
            used_local_news,
            grounding_ms,
            headline,
        )

        if self.telemetry is not None and telemetry_enabled and include_local_news and web_grounding_enabled:
            self.telemetry.emit(
                "call_events",
                asdict(
                    CallEventMetric.from_dict(
                        f"motivation-{uuid.uuid4().hex[:10]}",
                        user_hash or "anonymous",
                        "motivation.news_grounded",
                        {
                            "city": clean_city,
                            "emotion": emotion,
                            "source": source,
                            "grounding_ms": grounding_ms,
                            "results_count": len(news_items),
                            "used_local_news": used_local_news,
                            "news_headline": headline or "",
                            "timed_out": news_timed_out,
                        },
                    )
                ),
            )

        return MotivationSuggestionOutcome(
            motivation=suggestion,
            source=source,
            used_local_news=used_local_news,
            news_headline=headline,
            news_url=news_url,
            city=clean_city,
            news_candidates_count=len(news_items),
            grounding_ms=grounding_ms,
            timed_out=news_timed_out,
        )

    async def _fetch_local_major_news(
        self,
        *,
        city: str,
        language: VoiceLanguage,
    ) -> tuple[list[SearchResult], float, bool]:
        cache_key = (id(self.search_provider), city.lower(), language.value)
        now = time.monotonic()
        if self.news_cache_ttl_seconds > 0:
            cached = _NEWS_CACHE.get(cache_key)
            if cached is not None and (now - cached[0]) < self.news_cache_ttl_seconds:
                return list(cached[1]), 0.0, False

        start_ns = time.monotonic_ns()
        timed_out = False
        raw_results: list[SearchResult] = []

        city_lower = city.lower()
        country_info = _CITY_COUNTRY_MAP.get(city_lower)
        country_name = country_info[0] if country_info else None
        local_template = (
            country_info[1]
            if country_info
            else _LANGUAGE_LOCAL_QUERY_TEMPLATE.get(language.value, "{city} local news today")
        )
        local_query = local_template.format(city=city)
        breaking_query = f"{city} news today"

        query_specs: list[dict[str, object]] = [
            {
                "query": local_query,
                "max_results": 4,
                "search_depth": "basic",
                "topic": "general",
                "time_range": "day",
                "country": country_name,
                "exclude_domains": _SOCIAL_EXCLUDED_DOMAINS,
                "include_published_date": True,
            },
            {
                "query": breaking_query,
                "max_results": 4,
                "search_depth": "fast",
                "topic": "news",
                "time_range": "day",
                "exclude_domains": _SOCIAL_EXCLUDED_DOMAINS,
                "include_published_date": True,
            },
        ]

        try:
            batches = await asyncio.wait_for(
                asyncio.gather(
                    *(self._invoke_search(spec) for spec in query_specs),
                    return_exceptions=True,
                ),
                timeout=self.news_timeout_seconds,
            )
            for batch in batches:
                if isinstance(batch, list):
                    raw_results.extend(batch)
                elif isinstance(batch, Exception):
                    logger.warning("Tavily local-news sub-query failed: %s", batch)
        except TimeoutError:
            timed_out = True
            logger.warning(
                "Tavily local-news scan timed out after %.1fs for city=%s",
                self.news_timeout_seconds,
                city,
            )

        grounding_ms = round((time.monotonic_ns() - start_ns) / 1_000_000.0, 3)
        curated = self._curate_local_news(raw_results, city=city, limit=5)

        if curated and self.news_cache_ttl_seconds > 0:
            _NEWS_CACHE[cache_key] = (time.monotonic(), list(curated))

        return curated, grounding_ms, timed_out

    async def _invoke_search(self, spec: dict[str, object]) -> list[SearchResult]:
        query = str(spec["query"])
        max_results = int(spec["max_results"])
        search_depth = str(spec["search_depth"])

        sig = inspect.signature(self.search_provider.search)
        params = sig.parameters
        accepts_kwargs = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())

        extra_kwargs: dict[str, object] = {}
        for key in (
            "topic",
            "time_range",
            "country",
            "include_domains",
            "exclude_domains",
            "include_published_date",
            "filter_by_published_date",
        ):
            val = spec.get(key)
            if val is not None and (accepts_kwargs or key in params):
                extra_kwargs[key] = val

        return await self.search_provider.search(
            query,
            max_results=max_results,
            search_depth=search_depth,
            **extra_kwargs,
        )

    @staticmethod
    def _curate_local_news(
        results: list[SearchResult],
        *,
        city: str,
        limit: int = 5,
    ) -> list[SearchResult]:
        city_lower = city.strip().lower()
        seen_urls: set[str] = set()
        seen_titles: set[str] = set()
        scored: list[tuple[int, float, SearchResult]] = []

        for item in results:
            title = " ".join(item.title.split()).strip()
            content = " ".join(item.content.split()).strip()
            url = item.url.strip()
            if not title and not content:
                continue

            norm_url = url.lower().rstrip("/")
            norm_title = title.lower()
            if norm_url and norm_url in seen_urls:
                continue
            if norm_title and norm_title in seen_titles:
                continue

            combined = f"{title} {content} {url}".lower()
            # Filter false-positive US "New Berlin" matches when searching for Berlin.
            if city_lower == "berlin" and "new berlin" in combined and "germany" not in combined and "berlin." not in norm_url and "deutsch" not in combined:
                continue

            city_terms = _CITY_ALIASES.get(city_lower, (city_lower,)) if city_lower else ()
            mentions_city = any(term in combined for term in city_terms) if city_terms else True
            # Drop ultra-low-relevance unrelated articles that don't mention the city at all.
            if not mentions_city and item.score < 0.08:
                continue

            if norm_url:
                seen_urls.add(norm_url)
            if norm_title:
                seen_titles.add(norm_title)

            city_priority = 1 if mentions_city else 0
            scored.append((city_priority, float(item.score or 0.0), item))

        scored.sort(key=lambda entry: (entry[0], entry[1]), reverse=True)
        return [entry[2] for entry in scored[:limit]]

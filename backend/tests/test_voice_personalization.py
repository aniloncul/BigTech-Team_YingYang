from __future__ import annotations

import asyncio
import io
import json
import urllib.parse
import wave
from typing import Any
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.domain.entities import VoiceLanguage
from app.main import create_app
from app.persistence.database import PERSONAS_BY_ID, build_dynamic_persona_from_caller
from app.providers.gradium.client import GradiumSpeechProvider, GradiumTTSStream
from app.voice.voice_profile import (
    AGE_SPEECH_PROFILES,
    EMOTION_SPEECH_PROFILES,
    SUPPORTED_LANGUAGES,
    apply_gradium_prosody,
    build_speech_direction_block,
    resolve_catalog_voice_id,
    resolve_gradium_voice_settings,
    resolve_persona_tts_config,
    sanitize_spoken_script,
    strip_gradium_tags,
)


def _dev_headers(client: TestClient, email: str = "voice-test@lifeline.de") -> dict[str, str]:
    resp = client.post("/v1/auth/dev", json={"email": email, "display_name": "Voice Tester"})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_gradium_catalog_differentiates_all_genders_ages_and_languages() -> None:
    genders = ("FEMALE", "MALE", "NEUTRAL")
    ages = ("20S", "30S", "40S", "50S+")

    for lang in SUPPORTED_LANGUAGES:
        seen_for_lang: set[str] = set()
        for gender in genders:
            for age in ages:
                vid = resolve_catalog_voice_id(
                    gender=gender,
                    age=age,
                    voice="URGENT",
                    language=lang,
                )
                assert vid, f"Empty voice_id for {lang}/{gender}/{age}"
                assert vid not in seen_for_lang, (
                    f"Duplicate voice_id {vid} across Gender×Age in lang={lang} at {gender}/{age}"
                )
                seen_for_lang.add(vid)

    # Verify Marcus Weber (boss, MALE) is no longer mapped to female Emma (`YTpq7expH9539ERJ`).
    assert PERSONAS_BY_ID["boss"].voice_ids["en"] != "YTpq7expH9539ERJ"
    assert PERSONAS_BY_ID["boss"].gender == "MALE"
    assert PERSONAS_BY_ID["mom"].gender == "FEMALE"
    assert PERSONAS_BY_ID["courier"].gender == "MALE"


def test_gradium_json_config_tuning_respects_emotion_age_and_bounds() -> None:
    frantic_young = resolve_gradium_voice_settings(
        gender="FEMALE", age="20S", voice="FRANTIC", language=VoiceLanguage.EN
    )
    worried_mature = resolve_gradium_voice_settings(
        gender="FEMALE", age="50S+", voice="WORRIED", language=VoiceLanguage.EN
    )
    urgent_40s = resolve_gradium_voice_settings(
        gender="MALE", age="40S", voice="URGENT", language=VoiceLanguage.DE
    )

    assert frantic_young.voice_id != worried_mature.voice_id
    assert frantic_young.padding_bonus < urgent_40s.padding_bonus < worried_mature.padding_bonus
    assert frantic_young.temp > urgent_40s.temp

    for cfg_obj in (frantic_young, worried_mature, urgent_40s):
        cfg_16k = cfg_obj.to_json_config(sample_rate=16000)
        assert -4.0 <= cfg_16k["padding_bonus"] <= 4.0
        assert 0.0 <= cfg_16k["temp"] <= 1.4
        assert cfg_16k["no_resampling_delay"] is True
        assert cfg_16k["rewrite_rules"] in SUPPORTED_LANGUAGES

        cfg_48k = cfg_obj.to_json_config(sample_rate=48000)
        assert "no_resampling_delay" not in cfg_48k

    assert frantic_young.model_name == "default"
    assert urgent_40s.model_name == "gradium-tts-beta-202611"
    assert worried_mature.model_name == "gradium-tts-beta-202611"

    persona = build_dynamic_persona_from_caller(
        caller_id="c1",
        name="Chloe",
        gender="FEMALE",
        age="20S",
        voice="PANICKED",
        motivation="Locked out with melting groceries",
    )
    persona_cfg = resolve_persona_tts_config(persona, VoiceLanguage.EN, sample_rate=16000)
    assert persona_cfg["padding_bonus"] < -1.0
    assert persona_cfg["temp"] >= 1.1
    assert persona_cfg["rewrite_rules"] == "en"


def test_sanitize_spoken_script_strips_quotes_stage_directions_and_prefixes() -> None:
    raw = 'Chloe: (panting) "Oh my god, *gasps* pick up — get outside right now!"\nSecond line ignored'
    cleaned = sanitize_spoken_script(raw)
    assert cleaned == "Oh my god, pick up — get outside right now!"
    assert "(" not in cleaned and "*" not in cleaned and '"' not in cleaned


def test_voice_preview_endpoint_uses_gemini_script_hd_48khz_wav_and_gradium_json_config(
    test_settings: Settings,
) -> None:
    app = create_app(test_settings)
    with TestClient(app) as client:
        headers = _dev_headers(client, email="preview-hd@lifeline.de")

        resp_female_20s = client.post(
            "/v1/voices/preview",
            headers=headers,
            json={
                "voice": "PANICKED",
                "gender": "FEMALE",
                "age": "20S",
                "language": "en",
                "caller_name": "Chloe (Roommate)",
                "motivation": "Locked myself out with melting groceries",
            },
        )
        assert resp_female_20s.status_code == 200
        assert resp_female_20s.headers["content-type"].startswith("audio/wav")
        assert resp_female_20s.headers["x-preview-source"] == "gemini"
        assert resp_female_20s.headers["x-voice-model"] == "default"
        assert float(resp_female_20s.headers["x-voice-padding-bonus"]) < -2.5
        assert float(resp_female_20s.headers["x-voice-temp"]) >= 1.2
        assert float(resp_female_20s.headers["x-voice-tempo"]) > 1.1
        assert float(resp_female_20s.headers["x-voice-target-dbfs"]) > -13.0
        assert "<break" not in urllib.parse.unquote(resp_female_20s.headers["x-preview-script"])

        with wave.open(io.BytesIO(resp_female_20s.content), "rb") as wf:
            assert wf.getframerate() == 48000
            assert wf.getnchannels() == 1
            assert wf.getsampwidth() == 2

        resp_male_50s = client.post(
            "/v1/voices/preview",
            headers=headers,
            json={
                "voice": "WORRIED",
                "gender": "MALE",
                "age": "50S+",
                "language": "en",
                "caller_name": "Dad",
                "motivation": "Dog ate chocolate off the counter",
            },
        )
        assert resp_male_50s.status_code == 200
        assert resp_male_50s.headers["x-voice-id"] != resp_female_20s.headers["x-voice-id"]
        assert resp_male_50s.headers["x-voice-model"] == test_settings.gradium_tts_model
        assert float(resp_male_50s.headers["x-voice-padding-bonus"]) > float(
            resp_female_20s.headers["x-voice-padding-bonus"]
        )
        assert float(resp_male_50s.headers["x-voice-target-dbfs"]) < float(
            resp_female_20s.headers["x-voice-target-dbfs"]
        )

        # Verify Neutral also gets a distinct voice_id.
        resp_neutral_20s = client.post(
            "/v1/voices/preview",
            headers=headers,
            json={"voice": "URGENT", "gender": "NEUTRAL", "age": "20S", "language": "en"},
        )
        assert resp_neutral_20s.status_code == 200
        assert resp_neutral_20s.headers["x-voice-id"] not in {
            resp_female_20s.headers["x-voice-id"],
            resp_male_50s.headers["x-voice-id"],
        }

        # Verify FakeSpeechProvider actually received `json_config`, 48kHz sample_rate, and prosody shaping.
        calls = app.state.container.speech_provider.synthesize_calls
        assert len(calls) == 3
        assert calls[0]["sample_rate"] == 48000
        assert calls[0]["json_config"]["padding_bonus"] < -1.0
        assert calls[0]["json_config"]["temp"] >= 1.1
        assert calls[0]["json_config"]["rewrite_rules"] == "en"
        assert "<break time=" in calls[0]["text"]

        # Verify graceful fallback if Gemini raises or times out.
        async def _boom(**_kwargs: Any) -> str:
            raise TimeoutError("simulated gemini timeout")

        with patch.object(app.state.container.llm_provider, "generate_preview_script", side_effect=_boom):
            resp_fb = client.post(
                "/v1/voices/preview",
                headers=headers,
                json={"voice": "WORRIED", "gender": "MALE", "age": "20S", "language": "de"},
            )
            assert resp_fb.status_code == 200
            assert resp_fb.headers["x-preview-source"] == "fallback"
            decoded_script = urllib.parse.unquote(resp_fb.headers["x-preview-script"])
            assert "Sorgen" in decoded_script


async def test_gradium_tts_stream_sends_json_config_in_setup_frame() -> None:
    sent_messages: list[dict[str, Any]] = []

    class FakeWS:
        async def send(self, payload: str) -> None:
            sent_messages.append(json.loads(payload))

        async def close(self) -> None:
            return None

        def __aiter__(self):
            return self

        async def __anext__(self) -> str:
            raise StopAsyncIteration

    fake_ws = FakeWS()
    with patch(
        "app.providers.gradium.client.websockets.connect",
        new=AsyncMock(return_value=fake_ws),
    ):
        stream = GradiumTTSStream(
            ws_url="wss://eu.api.gradium.ai/api/speech/tts",
            api_key="gd_test_key",
            language=VoiceLanguage.EN,
            voice_id="O0uTTRx5zcetDFX4",
            sample_rate=48000,
            json_config={"temp": 1.15, "padding_bonus": -1.45, "rewrite_rules": "en"},
        )
        await stream.connect()
        await asyncio.sleep(0.01)
        await stream.close()

    assert len(sent_messages) == 1
    setup = sent_messages[0]
    assert setup["type"] == "setup"
    assert setup["voice_id"] == "O0uTTRx5zcetDFX4"
    assert setup["output_format"] == "pcm_48000"
    assert setup["json_config"] == {
        "temp": 1.15,
        "padding_bonus": -1.45,
        "rewrite_rules": "en",
    }


def test_suggest_motivation_endpoint_generates_distinct_and_falls_back(
    test_settings: Settings,
) -> None:
    app = create_app(test_settings)
    with TestClient(app) as client:
        headers = _dev_headers(client, email="motivation@lifeline.de")

        first = client.post(
            "/v1/callers/suggest-motivation",
            headers=headers,
            json={
                "gender": "FEMALE",
                "age": "20S",
                "voice": "PANICKED",
                "caller_name": "Chloe",
                "language": "en",
                "previous_motivations": [],
            },
        )
        assert first.status_code == 200
        first_json = first.json()
        assert first_json["source"] == "gemini"
        assert len(first_json["motivation"]) >= 12

        # Regenerating with previous_motivations must produce a different suggestion.
        second = client.post(
            "/v1/callers/suggest-motivation",
            headers=headers,
            json={
                "gender": "FEMALE",
                "age": "20S",
                "voice": "PANICKED",
                "caller_name": "Chloe",
                "language": "en",
                "previous_motivations": [first_json["motivation"]],
            },
        )
        assert second.status_code == 200
        second_json = second.json()
        assert second_json["source"] == "gemini"
        assert second_json["motivation"] != first_json["motivation"]

        # Graceful fallback on Gemini failure/timeout still respects age + previous_motivations.
        async def _boom(**_kwargs: Any) -> str:
            raise TimeoutError("simulated timeout")

        with patch.object(
            app.state.container.llm_provider,
            "generate_motivation_suggestion",
            side_effect=_boom,
        ):
            fb1 = client.post(
                "/v1/callers/suggest-motivation",
                headers=headers,
                json={
                    "gender": "MALE",
                    "age": "50S+",
                    "voice": "WORRIED",
                    "language": "en",
                    "previous_motivations": [],
                },
            )
            assert fb1.status_code == 200
            assert fb1.json()["source"] == "fallback"
            fb1_text = fb1.json()["motivation"]

            fb2 = client.post(
                "/v1/callers/suggest-motivation",
                headers=headers,
                json={
                    "gender": "MALE",
                    "age": "50S+",
                    "voice": "WORRIED",
                    "language": "en",
                    "previous_motivations": [fb1_text],
                },
            )
            assert fb2.status_code == 200
            assert fb2.json()["source"] == "fallback"
            assert fb2.json()["motivation"] != fb1_text


async def test_esra_opening_greeting_and_system_prompt_never_leak_roommate_or_labels(
    tmp_path: Any,
) -> None:
    from app.agents.escape_context_agent import EscapeContextAgent
    from app.core.runtime_bus import InMemoryRuntimeBus
    from app.persistence.database import get_scenario
    from app.providers.clickhouse.batch_writer import TelemetryBatcher
    from app.providers.fakes.fake_providers import (
        FakeLLMStreamProvider,
        FakeSearchGroundingProvider,
        FakeSpeechProvider,
    )
    from app.voice.prompts import build_escape_system_prompt

    esra = build_dynamic_persona_from_caller(
        caller_id="custom-esra",
        name="Esra",
        gender="FEMALE",
        age="20S",
        voice="PANICKED",
        motivation="My car just died two blocks away in the rain — need you to come jump-start it now",
    )
    bad_date = get_scenario("bad_date")

    # 1. System prompt stays strictly first-person as Esra with zero `bad_date` / roommate bleed.
    sys_prompt = build_escape_system_prompt(
        persona=esra,
        scenario=bad_date,
        language=VoiceLanguage.EN,
        city="Berlin",
        alibi_text=esra.descriptions["en"],
        custom_context="Esra (PANICKED): My car just died two blocks away in the rain — need you to come jump-start it now",
    )
    assert "You ARE Esra" in sys_prompt
    assert "My car just died two blocks away in the rain" in sys_prompt
    assert "Awkward Date Exit" not in sys_prompt
    assert "roommate" not in sys_prompt.lower()
    assert "Esra (PANICKED):" not in sys_prompt

    # 2. EscapeContextAgent uses Gemini for in-character opening and never prepends roommate alibi.
    bus = InMemoryRuntimeBus()
    speech = FakeSpeechProvider()
    llm = FakeLLMStreamProvider()
    telemetry = TelemetryBatcher(fallback_dir=str(tmp_path / "tel_esra"))
    telemetry.start()
    agent = EscapeContextAgent(
        search_provider=FakeSearchGroundingProvider(),
        speech_provider=speech,
        runtime_bus=bus,
        telemetry=telemetry,
        llm_provider=llm,
    )
    grounded = await agent.prepare_call_context(
        call_id="call-esra-1",
        user_hash="uh_esra_12345678",
        persona=esra,
        scenario=bad_date,
        language=VoiceLanguage.EN,
        city="Berlin",
        custom_context="Esra (PANICKED): My car just died two blocks away in the rain — need you to come jump-start it now",
    )
    await telemetry.close()

    assert "roommate" not in grounded.alibi_text.lower()
    assert "Esra (PANICKED):" not in grounded.alibi_text
    assert "roommate" not in grounded.greeting_text.lower()
    assert "Esra (PANICKED):" not in grounded.greeting_text
    assert "sorry to interrupt" not in grounded.greeting_text.lower()
    assert speech.synthesize_calls[-1]["json_config"]["padding_bonus"] < -1.0
    assert speech.synthesize_calls[-1]["json_config"]["temp"] >= 1.1


def test_suggest_motivation_uses_compatible_tavily_local_news_and_skips_incompatible(
    test_settings: Settings,
) -> None:
    from app.domain.ports import SearchResult

    app = create_app(test_settings)
    with TestClient(app) as client:
        headers = _dev_headers(client, email="news-motivation@lifeline.de")

        # 1. Compatible local news (transit disruption + RUSHED emotion) is woven into the motivation.
        r1 = client.post(
            "/v1/callers/suggest-motivation",
            headers=headers,
            json={
                "gender": "MALE",
                "age": "30S",
                "voice": "RUSHED",
                "caller_name": "Dave",
                "language": "en",
                "city": "Berlin",
                "include_local_news": True,
                "previous_motivations": [],
            },
        )
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["source"] == "gemini"
        assert d1["used_local_news"] is True
        assert d1["city"] == "Berlin"
        assert d1["news_headline"] and "Berlin" in d1["news_headline"]
        assert d1["news_url"] and d1["news_url"].startswith("https://")
        assert "Berlin" in d1["motivation"]

        # 2. Incompatible news (soft culture/award story for PANICKED emotion) must NOT be forced.
        async def _irrelevant_news(*_args: Any, **_kwargs: Any) -> list[SearchResult]:
            return [
                SearchResult(
                    title="Berlin Film Festival Announces Retro Cinema Award",
                    url="https://example.de/culture/berlin-film-award",
                    content="Berlin organizers unveiled this winter's cinema retrospective jury lineup.",
                    score=0.95,
                    published_date="Sat, 28 Nov 2026 14:00:00 GMT",
                )
            ]

        with patch.object(
            app.state.container.search_provider,
            "search",
            side_effect=_irrelevant_news,
        ):
            r2 = client.post(
                "/v1/callers/suggest-motivation",
                headers=headers,
                json={
                    "gender": "FEMALE",
                    "age": "20S",
                    "voice": "PANICKED",
                    "caller_name": "Chloe",
                    "language": "en",
                    "city": "Berlin",
                    "include_local_news": True,
                    "previous_motivations": [],
                },
            )
        assert r2.status_code == 200
        d2 = r2.json()
        assert d2["source"] == "gemini"
        assert d2["used_local_news"] is False
        assert d2["news_headline"] is None
        assert d2["news_url"] is None
        assert "film festival" not in d2["motivation"].lower()

        # 3. include_local_news=False skips Tavily completely.
        search_called = False

        async def _spy_search(*_args: Any, **_kwargs: Any) -> list[SearchResult]:
            nonlocal search_called
            search_called = True
            return []

        with patch.object(
            app.state.container.search_provider,
            "search",
            side_effect=_spy_search,
        ):
            r3 = client.post(
                "/v1/callers/suggest-motivation",
                headers=headers,
                json={
                    "gender": "FEMALE",
                    "age": "20S",
                    "voice": "PANICKED",
                    "language": "en",
                    "city": "Berlin",
                    "include_local_news": False,
                    "previous_motivations": [],
                },
            )
        assert r3.status_code == 200
        assert search_called is False
        assert r3.json()["used_local_news"] is False

        # 4. Revoking web_grounding consent skips Tavily even when include_local_news=True.
        consent_res = client.put(
            "/v1/me/consents",
            headers=headers,
            json={"web_grounding": False},
        )
        assert consent_res.status_code == 200
        with patch.object(
            app.state.container.search_provider,
            "search",
            side_effect=_spy_search,
        ):
            r4 = client.post(
                "/v1/callers/suggest-motivation",
                headers=headers,
                json={
                    "gender": "MALE",
                    "age": "40S",
                    "voice": "URGENT",
                    "language": "en",
                    "city": "Berlin",
                    "include_local_news": True,
                    "previous_motivations": [],
                },
            )
        assert r4.status_code == 200
        assert search_called is False
        assert r4.json()["used_local_news"] is False

        # Re-enable consent and verify Tavily failure degrades gracefully to pure Gemini.
        client.put("/v1/me/consents", headers=headers, json={"web_grounding": True})

        async def _tavily_boom(*_args: Any, **_kwargs: Any) -> list[SearchResult]:
            raise RuntimeError("simulated Tavily outage")

        with patch.object(
            app.state.container.search_provider,
            "search",
            side_effect=_tavily_boom,
        ):
            r5 = client.post(
                "/v1/callers/suggest-motivation",
                headers=headers,
                json={
                    "gender": "MALE",
                    "age": "40S",
                    "voice": "URGENT",
                    "language": "en",
                    "city": "Berlin",
                    "include_local_news": True,
                    "previous_motivations": [],
                },
            )
        assert r5.status_code == 200
        d5 = r5.json()
        assert d5["source"] == "gemini"
        assert d5["used_local_news"] is False
        assert len(d5["motivation"]) >= 12


async def test_tavily_client_payload_respects_country_depth_and_news_filters() -> None:
    from app.providers.tavily.client import TavilySearchClient

    captured_payloads: list[dict[str, Any]] = []

    class _MockResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return {
                "results": [
                    {
                        "title": "Berlin Storm Warning",
                        "url": "https://example.de/berlin-storm",
                        "content": "Heavy rain and gusts hitting Berlin tonight.",
                        "score": 0.91,
                        "published_date": "Sat, 28 Nov 2026 20:00:00 GMT",
                    }
                ]
            }

    class _MockAsyncClient:
        async def post(self, _url: str, json: dict[str, Any]) -> _MockResponse:
            captured_payloads.append(json)
            return _MockResponse()

        async def aclose(self) -> None:
            return None

    client = TavilySearchClient(api_key="test-key", http_client=_MockAsyncClient())  # type: ignore[arg-type]

    # General + basic depth sends country and published_date flags.
    res1 = await client.search(
        "Berlin Nachrichten heute aktuell",
        max_results=4,
        search_depth="basic",
        topic="general",
        time_range="day",
        country="Germany",
        exclude_domains=["instagram.com"],
        include_published_date=True,
    )
    assert len(res1) == 1
    assert res1[0].published_date == "Sat, 28 Nov 2026 20:00:00 GMT"
    assert captured_payloads[0]["country"] == "Germany"
    assert captured_payloads[0]["time_range"] == "day"
    assert captured_payloads[0]["exclude_domains"] == ["instagram.com"]
    assert captured_payloads[0]["include_published_date"] is True

    # News + fast depth must NOT send country (Tavily rejects it with HTTP 400).
    await client.search(
        "Berlin news today",
        max_results=4,
        search_depth="fast",
        topic="news",
        time_range="day",
        country="Germany",
    )
    assert "country" not in captured_payloads[1]
    assert captured_payloads[1]["topic"] == "news"
    assert captured_payloads[1]["search_depth"] == "fast"


def test_parse_motivation_suggestion_response_handles_json_fences_and_plain_text() -> None:
    from app.domain.ports import SearchResult
    from app.voice.voice_profile import parse_motivation_suggestion_response

    items = [
        SearchResult(
            title="Berlin S-Bahn Disruption",
            url="https://example.de/sbahn",
            content="Signal issue across central S-Bahn lines.",
            score=0.9,
        )
    ]

    mot, used, item = parse_motivation_suggestion_response(
        '```json\n{"use_news": true, "news_index": 0, "motivation": "S-Bahn is totally stuck downtown — come pick me up!"}\n```',
        items,
    )
    assert used is True
    assert item is items[0]
    assert "S-Bahn" in mot

    mot2, used2, item2 = parse_motivation_suggestion_response(
        '{"use_news": false, "news_index": null, "motivation": "Locked myself out in the rain — come help right now"}',
        items,
    )
    assert used2 is False
    assert item2 is None
    assert "Locked myself out" in mot2

    mot3, used3, item3 = parse_motivation_suggestion_response(
        "Plain fallback line without json wrapper",
        items,
    )
    assert used3 is False
    assert item3 is None
    assert mot3 == "Plain fallback line without json wrapper"


def test_gradium_catalog_differentiates_all_emotions_across_gender_and_age() -> None:
    genders = ("FEMALE", "MALE", "NEUTRAL")
    ages = ("20S", "30S", "40S", "50S+")
    emotions = ("PANICKED", "RUSHED", "FRANTIC", "URGENT", "WORRIED")

    for lang in SUPPORTED_LANGUAGES:
        for emotion in emotions:
            seen: set[str] = set()
            for gender in genders:
                for age in ages:
                    vid = resolve_catalog_voice_id(
                        gender=gender, age=age, voice=emotion, language=lang
                    )
                    assert vid
                    assert vid not in seen, (
                        f"Duplicate voice_id {vid} in {lang}/{emotion} at {gender}/{age}"
                    )
                    seen.add(vid)


def test_emotion_and_age_speech_profiles_ordering_and_direction_block() -> None:
    assert (
        EMOTION_SPEECH_PROFILES["FRANTIC"].padding_bonus
        < EMOTION_SPEECH_PROFILES["PANICKED"].padding_bonus
        < EMOTION_SPEECH_PROFILES["RUSHED"].padding_bonus
        < EMOTION_SPEECH_PROFILES["URGENT"].padding_bonus
        < EMOTION_SPEECH_PROFILES["WORRIED"].padding_bonus
    )
    assert (
        AGE_SPEECH_PROFILES["20S"].padding_bonus_offset
        < AGE_SPEECH_PROFILES["30S"].padding_bonus_offset
        < AGE_SPEECH_PROFILES["40S"].padding_bonus_offset
        < AGE_SPEECH_PROFILES["50S+"].padding_bonus_offset
    )
    assert (
        AGE_SPEECH_PROFILES["20S"].pause_scale
        < AGE_SPEECH_PROFILES["30S"].pause_scale
        < AGE_SPEECH_PROFILES["40S"].pause_scale
        < AGE_SPEECH_PROFILES["50S+"].pause_scale
    )

    young_panic = build_speech_direction_block(
        gender="FEMALE", age="20S", voice="PANICKED", language=VoiceLanguage.EN
    )
    older_worried = build_speech_direction_block(
        gender="FEMALE", age="50S+", voice="WORRIED", language=VoiceLanguage.EN
    )
    assert "PANICKED" in young_panic
    assert "20S" in young_panic
    assert "roommate" not in young_panic.lower()
    assert "WORRIED" in older_worried
    assert "50S+" in older_worried
    assert young_panic != older_worried


def test_apply_gradium_prosody_shapes_pauses_per_emotion_and_age() -> None:
    import re

    # Single-clause sentence with no mid-sentence break markers passes through untouched.
    assert (
        apply_gradium_prosody(
            "See you soon, I'm waiting!", voice="WORRIED", age="50S+", language=VoiceLanguage.EN
        )
        == "See you soon, I'm waiting!"
    )

    # FRANTIC & RUSHED compress em-dashes so adrenaline delivery never stalls.
    frantic_line = apply_gradium_prosody(
        "Drop everything — get outside right now!", voice="FRANTIC", age="20S"
    )
    assert "—" not in frantic_line
    assert "<break" not in frantic_line
    assert apply_gradium_prosody("Drop everything —", voice="FRANTIC", age="20S") == "Drop everything,"
    assert "—" not in apply_gradium_prosody(
        "Quick — two minutes downstairs!", voice="RUSHED", age="30S"
    )

    # PANICKED converts dash to 1 calibrated crisp breath-catch scaled by age.
    panicked_20s = apply_gradium_prosody(
        "Wait, wait! Oh my god — something happened — get outside!",
        voice="PANICKED",
        age="20S",
    )
    panicked_50s = apply_gradium_prosody(
        "Wait, wait! Oh my god — something happened — get outside!",
        voice="PANICKED",
        age="50S+",
    )
    tags_20s = re.findall(r'<break time="([0-9.]+)s" />', panicked_20s)
    tags_50s = re.findall(r'<break time="([0-9.]+)s" />', panicked_50s)
    assert len(tags_20s) == 1 and len(tags_50s) == 1
    assert "—" not in panicked_20s
    assert 0.10 <= float(tags_20s[0]) < float(tags_50s[0]) <= 2.00
    assert " <break " in panicked_20s and "/> " in panicked_20s

    # WORRIED supports up to 2 anxious hesitation breaks scaled by age.
    worried_20s = apply_gradium_prosody(
        "Hey... um, I hate to bug you — could you step outside?",
        voice="WORRIED",
        age="20S",
    )
    worried_50s = apply_gradium_prosody(
        "Hey... um, I hate to bug you — could you step outside?",
        voice="WORRIED",
        age="50S+",
    )
    w_tags_20s = [float(x) for x in re.findall(r'<break time="([0-9.]+)s" />', worried_20s)]
    w_tags_50s = [float(x) for x in re.findall(r'<break time="([0-9.]+)s" />', worried_50s)]
    assert len(w_tags_20s) == 2 and len(w_tags_50s) == 2
    assert w_tags_20s[0] < w_tags_50s[0]
    assert "Hey... <break" in worried_20s and "Hey.. <break" not in worried_20s

    # URGENT adds one commanding micro-pause after opening attention-lock.
    urgent_40s = apply_gradium_prosody(
        "Listen to me. We have a serious problem. Step outside.",
        voice="URGENT",
        age="40S",
    )
    assert len(re.findall(r"<break\b", urgent_40s)) == 1
    assert strip_gradium_tags(urgent_40s) == "Listen to me. We have a serious problem. Step outside."


async def test_gradium_tts_stream_expressive_model_log_handling_and_fallback() -> None:
    import base64

    sent_setups: list[dict[str, Any]] = []
    call_index = 0
    pcm_payload = b"\x01\x02\x03\x04"

    class _FakeWS:
        def __init__(self, frames: list[str]) -> None:
            self._frames = iter(frames)

        async def send(self, payload: str) -> None:
            msg = json.loads(payload)
            if msg.get("type") == "setup":
                sent_setups.append(msg)

        async def close(self) -> None:
            return None

        def __aiter__(self):
            return self

        async def __anext__(self) -> str:
            try:
                return next(self._frames)
            except StopIteration as exc:
                raise StopAsyncIteration from exc

    async def _fake_connect(*_args: Any, **_kwargs: Any) -> _FakeWS:
        nonlocal call_index
        call_index += 1
        if call_index == 1:
            # First call: expressive model returns a warning log + an error frame -> triggers fallback.
            return _FakeWS(
                [
                    json.dumps({"type": "log", "level": "warning", "message": "beta model busy"}),
                    json.dumps({"type": "error", "code": 503, "message": "model unavailable"}),
                ]
            )
        # Second call: fallback to `default` model succeeds with log + audio + end_of_stream.
        return _FakeWS(
            [
                json.dumps({"type": "log", "level": "info", "message": "ready"}),
                json.dumps({"type": "audio", "audio": base64.b64encode(pcm_payload).decode("ascii")}),
                json.dumps({"type": "end_of_stream"}),
            ]
        )

    provider = GradiumSpeechProvider(
        api_key="gd_test_key",
        tts_model="gradium-tts-beta-202611",
    )
    with patch("app.providers.gradium.client.websockets.connect", new=AsyncMock(side_effect=_fake_connect)):
        out = await provider.synthesize_once(
            text="Wait, wait! Get outside right now!",
            language=VoiceLanguage.EN,
            voice_id="nPczCjzI2devNBz1zQrb",
            sample_rate=48000,
            json_config={"temp": 1.25, "padding_bonus": -1.55, "rewrite_rules": "en"},
        )

    assert out == pcm_payload
    assert len(sent_setups) == 2
    assert sent_setups[0]["model_name"] == "gradium-tts-beta-202611"
    assert sent_setups[1]["model_name"] == "default"


def test_audio_dynamics_creates_clear_loudness_tempo_and_age_contrast() -> None:
    import numpy as np

    from app.providers.fakes.fake_providers import generate_pcm_tone
    from app.voice.audio_dynamics import (
        StreamingAudioDynamicsProcessor,
        process_utterance_pcm,
        resolve_audio_dynamics,
    )

    frantic_20s = resolve_audio_dynamics("FRANTIC", "20S")
    panicked_20s = resolve_audio_dynamics("PANICKED", "20S")
    urgent_40s = resolve_audio_dynamics("URGENT", "40S")
    worried_50s = resolve_audio_dynamics("WORRIED", "50S+")

    # Clear emotion + age loudness, speed, and pitch-tension hierarchy within safe human bounds.
    assert frantic_20s.target_dbfs > panicked_20s.target_dbfs > urgent_40s.target_dbfs > worried_50s.target_dbfs
    assert frantic_20s.tempo > urgent_40s.tempo > worried_50s.tempo
    assert frantic_20s.semitones > urgent_40s.semitones > worried_50s.semitones
    assert frantic_20s.presence_db > worried_50s.presence_db
    assert worried_50s.warmth_db > frantic_20s.warmth_db

    # Synthesize speech-like bursts separated by a 400ms silence gap.
    sr = 16000
    burst = generate_pcm_tone(duration_ms=300.0, sample_rate=sr, freq_hz=300.0)
    silence = b"\x00\x00" * int(sr * 0.40)
    raw = burst + silence + burst

    out_frantic = process_utterance_pcm(raw, sample_rate=sr, voice="FRANTIC", age="20S")
    out_worried = process_utterance_pcm(raw, sample_rate=sr, voice="WORRIED", age="50S+")

    # FRANTIC must be noticeably shorter (pause trim + tempo) and louder (higher RMS) than WORRIED.
    assert len(out_frantic) < len(raw) < len(out_worried)
    rms_frantic = float(np.sqrt(np.mean(np.frombuffer(out_frantic, dtype=np.int16).astype(np.float64) ** 2)))
    rms_worried = float(np.sqrt(np.mean(np.frombuffer(out_worried, dtype=np.int16).astype(np.float64) ** 2)))
    assert rms_frantic > rms_worried * 1.8

    # Streaming processor preserves chunk safety, loudness hierarchy, and trims dead air for FRANTIC.
    s_frantic = StreamingAudioDynamicsProcessor(sample_rate=sr, voice="FRANTIC", age="20S")
    s_worried = StreamingAudioDynamicsProcessor(sample_rate=sr, voice="WORRIED", age="50S+")
    c_frantic = s_frantic.process_chunk(burst) + s_frantic.process_chunk(silence) + s_frantic.process_chunk(burst)
    c_worried = s_worried.process_chunk(burst) + s_worried.process_chunk(silence) + s_worried.process_chunk(burst)
    assert len(c_frantic) < len(c_worried)
    s_rms_f = float(np.sqrt(np.mean(np.frombuffer(c_frantic, dtype=np.int16).astype(np.float64) ** 2)))
    s_rms_w = float(np.sqrt(np.mean(np.frombuffer(c_worried, dtype=np.int16).astype(np.float64) ** 2)))
    assert s_rms_f > s_rms_w * 1.5

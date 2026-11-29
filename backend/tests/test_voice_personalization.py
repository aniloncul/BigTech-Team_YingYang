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
from app.providers.gradium.client import GradiumTTSStream
from app.voice.voice_profile import (
    SUPPORTED_LANGUAGES,
    resolve_catalog_voice_id,
    resolve_gradium_voice_settings,
    resolve_persona_tts_config,
    sanitize_spoken_script,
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
        assert -2.0 <= cfg_16k["padding_bonus"] <= 4.0
        assert 0.0 <= cfg_16k["temp"] <= 1.4
        assert cfg_16k["no_resampling_delay"] is True
        assert cfg_16k["rewrite_rules"] in SUPPORTED_LANGUAGES

        cfg_48k = cfg_obj.to_json_config(sample_rate=48000)
        assert "no_resampling_delay" not in cfg_48k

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
        assert float(resp_female_20s.headers["x-voice-padding-bonus"]) < -1.0
        assert float(resp_female_20s.headers["x-voice-temp"]) >= 1.1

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
        assert float(resp_male_50s.headers["x-voice-padding-bonus"]) > float(
            resp_female_20s.headers["x-voice-padding-bonus"]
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

        # Verify FakeSpeechProvider actually received `json_config` and 48kHz sample_rate.
        calls = app.state.container.speech_provider.synthesize_calls
        assert len(calls) == 3
        assert calls[0]["sample_rate"] == 48000
        assert calls[0]["json_config"]["padding_bonus"] < -1.0
        assert calls[0]["json_config"]["temp"] >= 1.1
        assert calls[0]["json_config"]["rewrite_rules"] == "en"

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

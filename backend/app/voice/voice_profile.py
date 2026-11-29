from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.domain.entities import Persona, VoiceLanguage

# ---------------------------------------------------------------------------
# Gradium TTS Voice Personalization Matrix & `json_config` Engine
#
# All voice_ids below are verified directly against Gradium's official catalog
# (`gradium-ai/gradium-py` Voice Library) across all 5 supported languages
# (en, de, fr, es, pt), with distinct Gender × Age × Emotion selections so
# toggling MALE / FEMALE / NEUTRAL or 20S / 30S / 40S / 50S+ always maps to a
# genuinely different speaker voice AND tailored `json_config` prosody.
# ---------------------------------------------------------------------------

SUPPORTED_LANGUAGES: tuple[str, ...] = ("en", "de", "fr", "pt", "es")

# Structure: _VOICE_CATALOG[lang][gender][age] = {
#   "default": voice_id,
#   optional emotion overrides ("PANICKED", "RUSHED", "FRANTIC", "URGENT", "WORRIED")
# }
_VOICE_CATALOG: dict[str, dict[str, dict[str, dict[str, str]]]] = {
    "en": {
        "FEMALE": {
            "20S": {
                "default": "O0uTTRx5zcetDFX4",  # Shelby — Young Adult Feminine, high-pitched, bright
                "PANICKED": "O0uTTRx5zcetDFX4",  # Shelby — high-pitched energetic
                "FRANTIC": "O0uTTRx5zcetDFX4",   # Shelby — high-pitched energetic
                "RUSHED": "ZZb4X9ueHSdRlv9q",    # Amanda — Young Adult Feminine, upbeat & fast
                "URGENT": "bvNlBZ3DWDoVy_Yc",    # Katherine — Young Adult Feminine, clear & focused
                "WORRIED": "i1kmq28cO60ia35K",   # Emily — Young Adult Feminine, warm & relatable
            },
            "30S": {
                "default": "ubuXFxVQwVYnZQhy",   # Eva — Adult Feminine, dynamic & lively
                "PANICKED": "yU6yxQ3e8LKRwU84",  # Allison — Adult Feminine, high-pitched high energy
                "FRANTIC": "yU6yxQ3e8LKRwU84",   # Allison — high energy
                "RUSHED": "ubuXFxVQwVYnZQhy",    # Eva — dynamic & lively
                "URGENT": "SG3KnxbSOkkrY097",    # Lauren — Adult Feminine, assertive urban businesswoman
                "WORRIED": "56DcpvEI0Gawpidh",   # Kaitlyn — Adult Feminine, warm helpful neighbor
            },
            "40S": {
                "default": "mn5sS7D8kYKETZXA",   # Samantha — Adult Feminine, authoritative managerial
                "PANICKED": "ikbJkd83GvuyoSLb",  # Stephanie — Adult Feminine, relatable mom
                "FRANTIC": "QPHuXnvRPQ57oXYy",   # Jasmine — Adult Feminine, commanding intensity
                "RUSHED": "mn5sS7D8kYKETZXA",    # Samantha — authoritative managerial
                "URGENT": "mn5sS7D8kYKETZXA",    # Samantha — authoritative managerial
                "WORRIED": "ikbJkd83GvuyoSLb",   # Stephanie — relatable mom
            },
            "50S+": {
                "default": "QZMzHBlnJRjll_71",   # Ashley — Adult Feminine, warm low-pitched aunt/mom
                "PANICKED": "QZMzHBlnJRjll_71",  # Ashley — warm low-pitched
                "FRANTIC": "2H4HY2CBNyJHBCrP",   # Christina — Adult Feminine, low-pitched intense
                "RUSHED": "2H4HY2CBNyJHBCrP",    # Christina — low-pitched business efficiency
                "URGENT": "2H4HY2CBNyJHBCrP",    # Christina — low-pitched business efficiency
                "WORRIED": "QZMzHBlnJRjll_71",   # Ashley — warm low-pitched supportive
            },
        },
        "MALE": {
            "20S": {
                "default": "XJc-Y9tkSd1UA7s4",   # Logan — Young Adult Masculine, energetic
                "PANICKED": "hOhCtzjR-cRG4T5T",  # Jesse — Young Adult Masculine, high-pitched airy
                "FRANTIC": "hOhCtzjR-cRG4T5T",   # Jesse — high-pitched expressive
                "RUSHED": "XJc-Y9tkSd1UA7s4",    # Logan — energetic fast coach vibe
                "URGENT": "ws0Wb0PZXl21_Bbz",    # Jordan — Young Adult Masculine, driving intensity
                "WORRIED": "OceLYI_PPbqsdgdV",   # David — Young Adult Masculine, college peer
            },
            "30S": {
                "default": "LFZvm12tW_z0xfGo",   # Kent — Adult Masculine, authentic friend
                "PANICKED": "HndphaVV7KTCfKQT",  # Richard — Adult Masculine, high-pitched excited
                "FRANTIC": "HndphaVV7KTCfKQT",   # Richard — intense high-energy
                "RUSHED": "CjQcj4yeIs6h0uAb",    # Kyle — Adult Masculine, energetic brisk
                "URGENT": "LFZvm12tW_z0xfGo",    # Kent — authentic direct friend
                "WORRIED": "4NU5PqxX2BdMEtWe",   # Nathan — Adult Masculine, warm neighbor
            },
            "40S": {
                "default": "KWJiFWu2O9nMPYcR",   # John — Adult Masculine, deep low-pitched resonant
                "PANICKED": "gTAO-3xLZ8_WSfbm",  # Robert — Adult Masculine, expressive actor polish
                "FRANTIC": "cu0XE3Cxmg_GmSJ3",   # Sean — Adult Masculine, spirited intense energy
                "RUSHED": "dh0EzP6jCroK6prq",    # Mark — Adult Masculine, low-pitched crisp radio
                "URGENT": "KWJiFWu2O9nMPYcR",    # John — deep low-pitched authoritative
                "WORRIED": "LqFNS0u6EII7VHBx",   # Jose — Adult Masculine, warm low-pitched mentor
            },
            "50S+": {
                "default": "-0MuXG9RcCsuSVtb",   # Austin — Mature Masculine, rough-textured elder
                "PANICKED": "-0MuXG9RcCsuSVtb",  # Austin — Mature Masculine
                "FRANTIC": "ixaCTlZ5Xqf2XzQH",   # Jacob — Mature Masculine, seasoned distinctive
                "RUSHED": "ixaCTlZ5Xqf2XzQH",    # Jacob — Mature Masculine
                "URGENT": "ixaCTlZ5Xqf2XzQH",    # Jacob — Mature Masculine, steady authority
                "WORRIED": "-0MuXG9RcCsuSVtb",   # Austin — Mature Masculine, warm grandfatherly
            },
        },
        "NEUTRAL": {
            "20S": {
                "default": "91EdXxJDbWICDBgz",   # Alex — Neutral, bright expressive
                "PANICKED": "91EdXxJDbWICDBgz",  # Alex — Neutral
                "FRANTIC": "91EdXxJDbWICDBgz",   # Alex — Neutral
                "RUSHED": "91EdXxJDbWICDBgz",    # Alex — Neutral
                "URGENT": "91EdXxJDbWICDBgz",    # Alex — Neutral
                "WORRIED": "kr-Om35JRqmA3Hzq",   # Olivia — Young Adult warm low-mid neutral timbre
            },
            "30S": {
                "default": "MQC0U1yWvZXrppaF",   # Kelsey — balanced everyday mid-range
                "PANICKED": "MQC0U1yWvZXrppaF",
                "FRANTIC": "9QHzSiOYUD-RzEzM",   # Jeremy — composed crisp mid-range
                "RUSHED": "MQC0U1yWvZXrppaF",
                "URGENT": "9QHzSiOYUD-RzEzM",
                "WORRIED": "MQC0U1yWvZXrppaF",
            },
            "40S": {
                "default": "c8BzreHTk1GG2R4z",   # Cameron — steady low-mid neutral
                "PANICKED": "dEcrv3B8XGHoox2_",  # Rachel — warm low-pitched balanced
                "FRANTIC": "c8BzreHTk1GG2R4z",
                "RUSHED": "c8BzreHTk1GG2R4z",
                "URGENT": "c8BzreHTk1GG2R4z",
                "WORRIED": "dEcrv3B8XGHoox2_",
            },
            "50S+": {
                "default": "MGiwMOFxVe4a2aSU",   # Morgan — warm airy calm
                "PANICKED": "MGiwMOFxVe4a2aSU",
                "FRANTIC": "PS7enm5lVZiIvEKV",   # Anna — warm steady
                "RUSHED": "PS7enm5lVZiIvEKV",
                "URGENT": "PS7enm5lVZiIvEKV",
                "WORRIED": "MGiwMOFxVe4a2aSU",
            },
        },
    },
    "de": {
        "FEMALE": {
            "20S": {
                "default": "hXjVvZ6oDDGQAQFj",   # Stefanie — Young Adult Feminine
                "WORRIED": "FRTqjB2TL-Ix9GXW",   # Julia — relatable student
            },
            "30S": {
                "default": "-uP9MuGtBqAvEyxI",   # Mia — energetic German flagship
                "PANICKED": "fJDF4lEH590XplFv",  # Michelle — high energy
                "FRANTIC": "fJDF4lEH590XplFv",
            },
            "40S": {
                "default": "bauuigqCZbJFfk5q",   # Melanie — deep professional
                "WORRIED": "VXA4-0_ZN4o8q3vK",   # Franziska — warm supportive
            },
            "50S+": {
                "default": "ApPgTz3nMHOsWxhK",   # Sarah — warm low-pitched confidant
                "URGENT": "AEJ61XaIaRill4cJ",    # Katharina — steady low-pitched
            },
        },
        "MALE": {
            "20S": {
                "default": "H0GE4TqfCQGmpQhL",   # Daniel — friendly student peer
                "PANICKED": "42-EbMFThYfhVB83",  # Fabian — high energy
                "FRANTIC": "42-EbMFThYfhVB83",
            },
            "30S": {
                "default": "WxHB2b5HxA0Kuq5u",   # Christian — energetic
                "URGENT": "0y1VZjPabOBU3rWy",    # Maximilian — flagship
            },
            "40S": {
                "default": "5UkFVe2B8OqLo-5R",   # Lukas — low-pitched seasoned expert
                "WORRIED": "IIZIkBSZAmb9nFZb",   # Moritz — smooth low-pitched
            },
            "50S+": {
                "default": "KEMqb7dQlTCAEUx6",   # Sebastian — Mature Masculine grandfather
                "URGENT": "vbg20SqFS_gBntTQ",    # Hans — calm low-pitched
            },
        },
        "NEUTRAL": {
            "20S": {"default": "xq0vDziADfAmg6Uh"},  # Tom — airy high pitch
            "30S": {"default": "Cw79FL0p0J6UM9El"},  # Marcel — balanced clear
            "40S": {"default": "D8iRHK1qJhqfE00v"},  # Anna — balanced airy
            "50S+": {"default": "6tFmjkrmrdhO2bXV"},  # Jonas — warm contemplative
        },
    },
    "fr": {
        "FEMALE": {
            "20S": {
                "default": "TJv-kucMsUo24VQe",   # Justine — Young Adult upbeat
                "WORRIED": "3mM3xaoFjNMQa22C",   # Jade — Young Adult clear
            },
            "30S": {
                "default": "k1wgs3k8-wRxTJO6",   # Julie — enthusiastic
                "WORRIED": "b35yykvVppLXyw_l",   # Elise — warm flagship
            },
            "40S": {
                "default": "zba0owtqy4Gnewn9",   # Élodie — confident
                "WORRIED": "1VAVLmmbQFDw7TMn",   # Marion — warm trustworthy
            },
            "50S+": {
                "default": "GmGF_3ETsY2Zq7_w",   # Marine — warm nurturing
                "URGENT": "QkmUhBH4hIV2_BkY",    # Sarah — confident compassionate
            },
        },
        "MALE": {
            "20S": {
                "default": "AroCL6f1qizjiZ_a",   # Pierre — Young Adult energetic
                "WORRIED": "0LMAi0x_YVG_GLeM",   # Adrien — Young Adult warm
            },
            "30S": {
                "default": "WWHSNJCSTm77dyGd",   # Valentin — lively enthusiasm
                "URGENT": "axlOaUiFyOZhy4nv",    # Leo — flagship
            },
            "40S": {
                "default": "D-IpHY1UI0iX9xQD",   # Mathieu — assertive executive
                "FRANTIC": "hx1RAC4Lqd9xyTAr",   # Antoine — gritty intense
            },
            "50S+": {
                "default": "B09t5S64xLaKwXeW",   # Vincent — warm wise
                "URGENT": "aNiSRZ0BhQxO1FPx",    # Adam — formal calm
            },
        },
        "NEUTRAL": {
            "20S": {"default": "L6OaiBybqikfCBk0"},  # Manu — Young Adult smooth
            "30S": {"default": "w9V1722uEmTkWqnR"},  # Camille — lively balanced
            "40S": {"default": "twLGV8mrH_ycNpUn"},  # Clément — sincere
            "50S+": {"default": "BbLb4TxdlrldgpHI"},  # Marie — calm empathetic
        },
    },
    "es": {
        "FEMALE": {
            "20S": {
                "default": "zhH3lPUo-JxmlOJT",   # Carmen — Young Adult energetic
                "WORRIED": "VAb2M8nKHlUUZBk4",   # Marta — Young Adult Gen Z
            },
            "30S": {
                "default": "Bwl2KLUPxf82_ZaJ",   # Cristina — vibrant resonant
                "WORRIED": "B36pbz5_UoWn4BDl",   # Valentina — warm flagship
            },
            "40S": {"default": "lPCVUcicz2XRaLE3"},  # Sara — knowledgeable clear
            "50S+": {"default": "s4CzgVHP5cEkB9LD"},  # Sofia — soft low-pitched measured
        },
        "MALE": {
            "20S": {
                "default": "-8ZoUJpVU98rxpv9",   # Sergio MX — Young Adult energetic
                "WORRIED": "r5WB0b126tlHSrku",   # Adrián — Young Adult smooth
            },
            "30S": {
                "default": "zdE2H9vw2vcMl_Pt",   # David — smooth lively
                "URGENT": "xu7iJ_fn2ElcWp2s",    # Sergio ES — flagship
            },
            "40S": {
                "default": "R3L8t75ZEoZCPUA9",   # Daniel — confident low-pitched
                "WORRIED": "yPxeHKlCzaHeKd_V",   # Carlos — warm versatile
            },
            "50S+": {"default": "aCWBiYUiQ4VwW8_b"},  # Pablo — warm low-pitched authority
        },
        "NEUTRAL": {
            "20S": {"default": "ynR4CAbXMiOv-vGC"},  # Ana — Young Adult versatile
            "30S": {"default": "h39kz1iyoymcjcqh"},  # Alberto — Young Adult warm
            "40S": {"default": "k2B3TJiffePxjeBn"},  # María — warm smooth
            "50S+": {"default": "wGhY_zZCoQ5gB0ce"},  # Javier — warm smooth
        },
    },
    "pt": {
        "FEMALE": {
            "20S": {"default": "B6aHVROMF8FuKR07"},  # Juliana — Young Adult energetic
            "30S": {
                "default": "Du_Dcv4fgXBDdubR",   # Bruna — high-pitched energetic
                "WORRIED": "pYcGZz9VOo4n2ynh",   # Alice — warm flagship
            },
            "40S": {
                "default": "24cfpJbYGXZLE39T",   # Ana — neighborly
                "URGENT": "Fmt16x6anKfMMeSx",    # Jéssica — clear professional
            },
            "50S+": {
                "default": "h6qFHXR3-bqPg_PE",   # Letícia — warm empathetic
                "URGENT": "xB86uC_i8sO2U41-",    # Laura — smooth measured
            },
        },
        "MALE": {
            "20S": {
                "default": "8QUaJGjSFdgHkuI8",   # Fernando — Young Adult friendly
                "URGENT": "Yee42wDKxEFHi0BS",    # Pedro — Young Adult steady
            },
            "30S": {
                "default": "4ubKCfFxLeBg-cbl",   # Gabriel — energetic charismatic
                "WORRIED": "M-FvVo9c-jGR4PgP",   # Davi — flagship
            },
            "40S": {
                "default": "wT1bHy1Vq_0Bn73I",   # Matheus — resonant authority
                "FRANTIC": "YUKEEk7Y4Igsj1Ts",   # Leonardo — dynamic varied
            },
            "50S+": {
                "default": "L7890s1B44FqSiGC",   # Frederico — clear low-pitched
                "WORRIED": "hAdJ9w9xBQkFgrRl",   # Eduardo — smooth low-pitched
            },
        },
        "NEUTRAL": {
            "20S": {"default": "T4yRIRCLji61Fz-N"},  # Gustavo — high-pitched friendly
            "30S": {"default": "73lMH7Zcc411nxJz"},  # Maria — cheerful
            "40S": {"default": "QZtWUy8jmIroWiOu"},  # Thiago — balanced warm
            "50S+": {"default": "AaTW_13X1yYe_OnX"},  # Lucas — warm low-pitched
        },
    },
}

# Emotion-driven Gradium `json_config` tuning (within Gradium's official tested spans:
# `padding_bonus`: -2.0..4.0 where negative=faster, positive=slower;
# `temp`: 0.0..1.4 where higher=more expressive/dynamic prosody, default=0.7).
_EMOTION_TTS_TUNING: dict[str, tuple[float, float]] = {
    # emotion: (padding_bonus, temp)
    "FRANTIC": (-1.5, 1.20),
    "PANICKED": (-1.2, 1.15),
    "RUSHED": (-1.0, 0.95),
    "URGENT": (-0.6, 0.85),
    "WORRIED": (0.15, 1.00),
    # Legacy catalog default_tone mappings
    "PROFESSIONAL_URGENT": (-0.5, 0.85),
    "WARM_CONCERNED": (0.2, 0.95),
    "BRISK_PRACTICAL": (-0.9, 0.90),
}

# Subtle age-group cadence adjustment on `padding_bonus` so 20s feel brisker
# and 50s+ feel slightly more grounded/deliberate.
_AGE_PADDING_OFFSET: dict[str, float] = {
    "20S": -0.25,
    "30S": 0.0,
    "40S": 0.20,
    "50S+": 0.45,
}

# Age/gender speaking guidance fed into Gemini prompts (both previews & live calls).
_AGE_VOICE_GUIDANCE: dict[str, str] = {
    "20S": "young adult in their 20s — casual, raw, spontaneous everyday speech",
    "30S": "adult in their 30s — direct, grounded, realistic everyday speech",
    "40S": "adult in their 40s — seasoned, firm, assured speech",
    "50S+": "older adult in their 50s or 60s — mature, parental/experienced, deliberate phrasing",
}

_GENDER_VOICE_GUIDANCE: dict[str, str] = {
    "FEMALE": "female caller",
    "MALE": "male caller",
    "NEUTRAL": "gender-neutral caller",
}

_EMOTION_VOICE_GUIDANCE: dict[str, str] = {
    "PANICKED": "panicked and breathless — urgent interrupted phrasing, short exclamations, genuine alarm",
    "RUSHED": "rushed and tense — fast impatient cadence, watching the clock, zero small talk",
    "FRANTIC": "frantic and high-stress — clipped high-stakes bursts, overwhelmed, demanding immediate action",
    "URGENT": "stern, direct, and urgent — serious tone, pressing problem that cannot wait",
    "WORRIED": "anxious and worried — caring, slightly hesitant, genuinely concerned tone",
}

_LANGUAGE_DISPLAY_NAMES: dict[str, str] = {
    "en": "English",
    "de": "German",
    "fr": "French",
    "pt": "Portuguese",
    "es": "Spanish",
}


def normalize_gender(gender: str | None) -> str:
    val = (gender or "NEUTRAL").strip().upper()
    if val in ("FEMALE", "MALE", "NEUTRAL"):
        return val
    return "NEUTRAL"


def normalize_age(age: str | None) -> str:
    val = (age or "30S").strip().upper()
    if val in ("20S", "30S", "40S", "50S+"):
        return val
    if val in ("50S", "60S", "50+", "MATURE"):
        return "50S+"
    return "30S"


def normalize_voice_emotion(voice: str | None) -> str:
    val = (voice or "URGENT").strip().upper()
    if val in _EMOTION_TTS_TUNING:
        return val
    return "URGENT"


@dataclass(frozen=True, slots=True)
class GradiumVoiceSettings:
    """Resolved Gradium voice_id and `json_config` parameters for a caller profile."""

    voice_id: str
    padding_bonus: float
    temp: float
    rewrite_rules: str
    no_resampling_delay: bool = True

    def to_json_config(self, *, sample_rate: int = 16000) -> dict[str, Any]:
        cfg: dict[str, Any] = {
            "temp": round(self.temp, 2),
            "padding_bonus": round(self.padding_bonus, 2),
            "rewrite_rules": self.rewrite_rules,
        }
        # `no_resampling_delay` drops the 40ms silence pad on resampled PCM formats.
        if sample_rate != 48000:
            cfg["no_resampling_delay"] = self.no_resampling_delay
        return cfg


def resolve_catalog_voice_id(
    *,
    gender: str,
    age: str,
    voice: str,
    language: VoiceLanguage | str = VoiceLanguage.EN,
) -> str:
    """Resolve a verified Gradium catalog voice_id for (language, gender, age, emotion)."""
    lang_code = language.value if isinstance(language, VoiceLanguage) else str(language).strip().lower()
    lang_map = _VOICE_CATALOG.get(lang_code) or _VOICE_CATALOG["en"]
    g = normalize_gender(gender)
    a = normalize_age(age)
    e = normalize_voice_emotion(voice)

    age_bucket = lang_map[g][a]
    return age_bucket.get(e, age_bucket["default"])


def resolve_voice_ids_for_profile(gender: str, age: str, voice: str) -> dict[str, str]:
    """Return a 5-language Gradium voice_id map for the given caller profile."""
    return {
        lang: resolve_catalog_voice_id(gender=gender, age=age, voice=voice, language=lang)
        for lang in SUPPORTED_LANGUAGES
    }


def resolve_gradium_voice_settings(
    *,
    gender: str,
    age: str,
    voice: str,
    language: VoiceLanguage = VoiceLanguage.EN,
    voice_id_override: str | None = None,
) -> GradiumVoiceSettings:
    """Compute both the Gradium `voice_id` and `json_config` parameters for a caller profile."""
    g = normalize_gender(gender)
    a = normalize_age(age)
    e = normalize_voice_emotion(voice)

    voice_id = voice_id_override or resolve_catalog_voice_id(
        gender=g, age=a, voice=e, language=language
    )
    base_padding, base_temp = _EMOTION_TTS_TUNING.get(e, (-0.5, 0.90))
    age_offset = _AGE_PADDING_OFFSET.get(a, 0.0)

    # Clamp strictly inside Gradium's official tuned bounds.
    padding_bonus = max(-2.0, min(4.0, base_padding + age_offset))
    temp = max(0.0, min(1.4, base_temp))

    return GradiumVoiceSettings(
        voice_id=voice_id,
        padding_bonus=padding_bonus,
        temp=temp,
        rewrite_rules=language.value,
        no_resampling_delay=True,
    )


def resolve_persona_tts_config(
    persona: Persona,
    language: VoiceLanguage,
    *,
    sample_rate: int = 16000,
) -> dict[str, Any]:
    """Build Gradium `json_config` for a seeded or dynamic `Persona`."""
    voice_key = persona.voice_style or persona.default_tone or "URGENT"
    settings = resolve_gradium_voice_settings(
        gender=persona.gender,
        age=persona.age,
        voice=voice_key,
        language=language,
        voice_id_override=persona.voice_ids.get(language.value, persona.voice_ids.get("en")),
    )
    return settings.to_json_config(sample_rate=sample_rate)


def build_preview_script_prompt(
    *,
    gender: str,
    age: str,
    voice: str,
    language: VoiceLanguage,
    caller_name: str | None = None,
    motivation: str | None = None,
) -> tuple[str, str]:
    """Build (system_prompt, user_prompt) for Gemini to generate a personalized preview line."""
    g = normalize_gender(gender)
    a = normalize_age(age)
    e = normalize_voice_emotion(voice)
    lang_name = _LANGUAGE_DISPLAY_NAMES.get(language.value, "English")

    gender_desc = _GENDER_VOICE_GUIDANCE[g]
    age_desc = _AGE_VOICE_GUIDANCE[a]
    emotion_desc = _EMOTION_VOICE_GUIDANCE.get(e, _EMOTION_VOICE_GUIDANCE["URGENT"])

    system_prompt = (
        "You write ultra-realistic, natural spoken phone-call voice preview lines for an AI voice actor. "
        f"Respond strictly in {lang_name}. "
        "Write ONE short spoken utterance (9 to 15 words, about 2 to 3.5 seconds spoken) that makes the "
        "speaker's exact age, persona, and emotion unmistakable through natural word choice, rhythm, "
        "and expressive punctuation (em-dashes, ellipses, short urgent bursts, exclamation or question marks). "
        "Output ONLY the raw spoken words. Never include quotation marks, speaker labels, markdown, emojis, "
        "parenthetical stage directions like (panting) or *sighs*, or XML/SSML tags."
    )

    clean_name = (caller_name or "").strip()
    clean_motivation = (motivation or "").strip()
    details = [
        f"Speaker profile: {gender_desc}, {age_desc}.",
        f"Emotional delivery: {emotion_desc}.",
    ]
    if clean_name:
        details.append(f"Caller name/role: {clean_name}.")
    if clean_motivation:
        details.append(f"Reason for calling: {clean_motivation[:220]}.")
    else:
        details.append("Scenario: Urgent phone call asking the recipient to step outside right now.")
    details.append("Generate the spoken phone preview line now:")

    return system_prompt, "\n".join(details)


_STAGE_DIRECTION_RE = re.compile(r"(\([^)]*\)|\[[^\]]*\]|\*[^*]*\*|<[^>]*>)")
_SPEAKER_PREFIX_RE = re.compile(r"^[A-Za-zÀ-ÿ0-9 _()-]{1,32}:\s+")


def sanitize_spoken_script(raw_text: str) -> str:
    """Clean LLM output so Gradium never reads quotes, markdown, or stage directions aloud."""
    text = raw_text.strip()
    if not text:
        return ""
    # Take first non-empty line if the model emitted multiple lines.
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    text = lines[0] if lines else ""
    text = _SPEAKER_PREFIX_RE.sub("", text)
    text = _STAGE_DIRECTION_RE.sub(" ", text)
    text = text.replace("**", "").replace("__", "").replace("`", "")
    text = text.strip(" \"'“”‘’«»")
    text = " ".join(text.split())
    if len(text) > 220:
        clipped = text[:220].rsplit(" ", 1)[0].rstrip(",;:-")
        if clipped and clipped[-1] not in ".!?":
            clipped += "!"
        text = clipped
    return text


# Age- & emotion-differentiated localized fallback scripts (used in fake mode or if Gemini times out).
_FALLBACK_PREVIEW_SCRIPTS: dict[str, dict[str, dict[str, str]]] = {
    "en": {
        "20S": {
            "PANICKED": "Oh my god, finally you picked up — something crazy just happened, get outside right now!",
            "RUSHED": "Yo, sorry to interrupt, I'm literally downstairs with two minutes before I get towed — come out!",
            "FRANTIC": "Drop everything right now! Seriously, everything is blowing up here and I can't handle it alone!",
            "URGENT": "Hey, sorry to cut in — we've got a real problem right now, can you step out for a sec?",
            "WORRIED": "Hey... sorry to bug you, I'm honestly kinda freaking out a little — can you step outside?",
        },
        "30S": {
            "PANICKED": "Thank god you answered — something just happened outside, please step out right now!",
            "RUSHED": "Hey, sorry to cut in, I'm right downstairs and my meter's almost up — come out for two minutes.",
            "FRANTIC": "Please step outside immediately! Everything's going sideways and I need you here right now!",
            "URGENT": "Sorry to interrupt, something urgent just came up and I need you on the line immediately.",
            "WORRIED": "Hey, hate to interrupt, I'm really worried about something — can you step out for a minute?",
        },
        "40S": {
            "PANICKED": "Listen to me — something serious just happened, step outside and take this call right now!",
            "RUSHED": "Quick heads-up, I'm at the curb and I've got less than three minutes — step out now.",
            "FRANTIC": "We have a major situation here, stop what you're doing and get outside immediately!",
            "URGENT": "Sorry to pull you away — we have an urgent blocker and I need your call right now.",
            "WORRIED": "Hey, sorry to bother you... something came up and I'm honestly worried. Can you step outside?",
        },
        "50S+": {
            "PANICKED": "Oh thank goodness you picked up! Something happened at the house — please step outside right now!",
            "RUSHED": "Sorry to rush you, I'm parked right out front and can't stay long — can you come out now?",
            "FRANTIC": "Please step out right away, everything's turned upside down here and I really need your help!",
            "URGENT": "I'm sorry to interrupt, but this can't wait — please step outside so we can sort this out.",
            "WORRIED": "Hey... I really hate to interrupt you, I'm just so worried — could you step out for a minute?",
        },
    },
    "de": {
        "20S": {
            "PANICKED": "Oh Gott, endlich gehst du ran — hier ist gerade was Krasses passiert, komm sofort raus!",
            "RUSHED": "Hey, sorry — ich stehe direkt unten und hab echt nur zwei Minuten, komm kurz raus!",
            "FRANTIC": "Lass alles stehen und liegen! Hier bricht gerade alles zusammen, ich brauch dich sofort!",
            "URGENT": "Hey, sorry für die Störung — es gibt gerade ein echtes Problem, kannst du kurz rauskommen?",
            "WORRIED": "Hey... tut mir leid zu stören, ich mache mir echt Sorgen — kannst du mal kurz vor die Tür?",
        },
        "30S": {
            "PANICKED": "Zum Glück gehst du ran — draußen ist gerade etwas passiert, komm bitte sofort raus!",
            "RUSHED": "Hey, ich stehe schon unten und bin total in Eile — hast du genau zwei Minuten?",
            "FRANTIC": "Komm bitte sofort raus! Hier läuft gerade alles aus dem Ruder und ich kann nicht warten!",
            "URGENT": "Entschuldige die Störung, es gibt ein dringendes Problem — kannst du kurz telefonieren?",
            "WORRIED": "Hey, ich wollte dich nicht stören, aber ich mache mir wirklich Sorgen — kommst du kurz raus?",
        },
        "40S": {
            "PANICKED": "Hör zu — es ist gerade etwas Ernstes passiert, geh bitte sofort vor die Tür!",
            "RUSHED": "Kurz und knapp, ich warte unten und habe keine drei Minuten mehr — komm bitte raus.",
            "FRANTIC": "Wir haben hier eine echte Krisensituation, komm bitte unverzüglich nach draußen!",
            "URGENT": "Sorry, dass ich unterbreche — wir haben einen kritischen Blocker und brauchen dich sofort.",
            "WORRIED": "Entschuldige bitte... es ist etwas vorgefallen und ich bin besorgt. Kannst du kurz rausgehen?",
        },
        "50S+": {
            "PANICKED": "Gott sei Dank gehst du ran! Zu Hause ist etwas passiert — bitte geh sofort kurz raus!",
            "RUSHED": "Verzeih die Eile, ich halte direkt draußen und kann nicht parken — kommst du kurz runter?",
            "FRANTIC": "Bitte komm sofort heraus, hier geht gerade alles drunter und drüber und ich brauche dich!",
            "URGENT": "Es tut mir leid zu stören, aber das kann nicht warten — bitte geh kurz vor die Tür.",
            "WORRIED": "Hallo... ich möchte dich wirklich nicht stören, aber ich bin sehr besorgt — hast du eine Minute?",
        },
    },
    "fr": {
        "20S": {
            "PANICKED": "Oh mon dieu, enfin tu décroches — il vient de se passer un truc grave, sors tout de suite !",
            "RUSHED": "Salut, désolé, je suis juste en bas et j'ai deux minutes chrono — descends vite !",
            "FRANTIC": "Lâche tout maintenant ! Tout part en vrille ici et j'ai besoin de toi tout de suite !",
            "URGENT": "Désolé de couper, on a un vrai souci là — tu peux sortir deux secondes ?",
            "WORRIED": "Salut... désolé de te déranger, je suis vraiment inquiet — tu peux sortir une minute ?",
        },
        "30S": {
            "PANICKED": "Dieu merci tu réponds — il y a un gros problème dehors, sors tout de suite !",
            "RUSHED": "Désolé d'interrompre, je suis en bas et je ne peux pas attendre — viens deux minutes.",
            "FRANTIC": "Sors immédiatement s'il te plaît ! Tout déraille ici et je ne peux plus attendre !",
            "URGENT": "Désolé de te déranger, c'est une urgence — tu peux prendre cet appel dehors maintenant ?",
            "WORRIED": "Salut, je déteste t'interrompre mais je m'inquiète vraiment — tu peux sortir une minute ?",
        },
        "40S": {
            "PANICKED": "Écoute-moi bien — il vient d'arriver quelque chose de sérieux, sors immédiatement !",
            "RUSHED": "Je fais vite, je suis devant la porte et j'ai moins de deux minutes — sors maintenant.",
            "FRANTIC": "On a une situation critique ici, arrête ce que tu fais et sors tout de suite !",
            "URGENT": "Navré de t'interrompre, nous avons un blocage urgent et j'ai besoin de toi maintenant.",
            "WORRIED": "Excuse-moi de te déranger... quelque chose m'inquiète beaucoup. Tu peux sortir un instant ?",
        },
        "50S+": {
            "PANICKED": "Ah, heureusement que tu réponds ! Il s'est passé quelque chose à la maison — sors vite !",
            "RUSHED": "Pardon de te presser, je suis garé devant et je ne peux pas rester — tu descends ?",
            "FRANTIC": "S'il te plaît sors tout de suite, tout est sens dessus dessous ici, j'ai besoin de toi !",
            "URGENT": "Je suis désolé d'insister mais ça ne peut pas attendre — sors deux minutes s'il te plaît.",
            "WORRIED": "Allô... pardon de te déranger, je suis tellement inquiet — tu peux sortir une petite minute ?",
        },
    },
    "es": {
        "20S": {
            "PANICKED": "¡Por fin contestas! Acaba de pasar algo horrible — ¡sal ahora mismo, por favor!",
            "RUSHED": "Oye, perdón por cortar, estoy justo abajo y solo tengo dos minutos — ¡baja ya!",
            "FRANTIC": "¡Deja todo ahora mismo! ¡Aquí se está descontrolando todo y no puedo solo!",
            "URGENT": "Perdona que interrumpa — tenemos un problema serio ahora mismo, ¿puedes salir un segundo?",
            "WORRIED": "Oye... siento molestarte, de verdad estoy muy preocupado — ¿puedes salir un minuto?",
        },
        "30S": {
            "PANICKED": "¡Menos mal que contestas! Acaba de pasar algo urgente afuera, ¡sal ahora mismo!",
            "RUSHED": "Perdona, estoy abajo con muchísima prisa — ¿puedes salir solo dos minutos?",
            "FRANTIC": "¡Por favor sal de inmediato! ¡Todo se está complicando aquí y no puedo esperar más!",
            "URGENT": "Disculpa la interrupción, surgió algo urgente y necesito hablar contigo ahora mismo.",
            "WORRIED": "Oye, odio molestarte pero estoy bastante preocupado — ¿puedes salir un momento?",
        },
        "40S": {
            "PANICKED": "Escúchame — acaba de ocurrir algo grave, sal afuera y atiende esto ahora mismo.",
            "RUSHED": "Voy rápido, estoy en la puerta y no tengo ni tres minutos — sal un momento ya.",
            "FRANTIC": "¡Tenemos una crisis ahora mismo, deja lo que estás haciendo y sal de inmediato!",
            "URGENT": "Siento sacarte de ahí, pero tenemos un asunto crítico que requiere tu atención ya.",
            "WORRIED": "Perdona que te moleste... pasó algo que me tiene muy intranquilo. ¿Puedes salir un minuto?",
        },
        "50S+": {
            "PANICKED": "¡Ay, gracias a Dios que contestas! Pasó algo en casa — ¡por favor sal ahora mismo!",
            "RUSHED": "Perdona la prisa, estoy estacionado afuera y no me dejan quedar — ¿bajas un segundo?",
            "FRANTIC": "¡Sal en cuanto puedas, por favor! Todo está patas arriba aquí y te necesito ya.",
            "URGENT": "Siento mucho interrumpirte, pero esto no puede esperar — sal un momento, por favor.",
            "WORRIED": "Hola... perdona que te moleste, es que estoy muy preocupado — ¿puedes salir un minutito?",
        },
    },
    "pt": {
        "20S": {
            "PANICKED": "Meu Deus, ainda bem que você atendeu — acabou de acontecer uma coisa séria, sai agora!",
            "RUSHED": "Ei, desculpa cortar, tô aqui embaixo e só tenho dois minutos — desce rapidinho!",
            "FRANTIC": "Larga tudo agora! Sério, tá tudo dando errado aqui e eu preciso de você já!",
            "URGENT": "Desculpa interromper — deu um problema sério agora, consegue sair um segundo?",
            "WORRIED": "Ei... desculpa incomodar, tô bem preocupado de verdade — pode sair um minutinho?",
        },
        "30S": {
            "PANICKED": "Ainda bem que atendeu — aconteceu uma emergência aqui fora, sai agora mesmo!",
            "RUSHED": "Oi, desculpa a pressa, tô aqui na porta e não posso esperar — vem dois minutos.",
            "FRANTIC": "Por favor, sai imediatamente! Tá tudo saindo do controle aqui e não dá pra esperar!",
            "URGENT": "Desculpa interromper, surgiu uma urgência e preciso falar com você agora mesmo.",
            "WORRIED": "Oi, odeio incomodar, mas tô bem preocupado — você consegue sair um minutinho?",
        },
        "40S": {
            "PANICKED": "Escuta — aconteceu algo grave agora, sai aí fora pra resolvermos isso imediatamente!",
            "RUSHED": "Bem rápido, tô parado aqui na frente e só tenho dois minutos — sai agora.",
            "FRANTIC": "A situação aqui ficou crítica, para tudo o que tá fazendo e vem pra fora agora!",
            "URGENT": "Desculpa te tirar daí, temos um problema urgente e preciso da sua resposta agora.",
            "WORRIED": "Desculpa te incomodar... aconteceu uma coisa que me deixou preocupado. Pode sair um instante?",
        },
        "50S+": {
            "PANICKED": "Graças a Deus você atendeu! Aconteceu uma coisa em casa — por favor, sai agora mesmo!",
            "RUSHED": "Desculpa a pressa, parei aqui na frente e não posso ficar — consegue descer agora?",
            "FRANTIC": "Sai agora, por favor! Tá tudo de cabeça pra baixo aqui e preciso muito da sua ajuda!",
            "URGENT": "Sinto muito interromper, mas isso não pode esperar — sai um minutinho, por favor.",
            "WORRIED": "Oi... desculpa atrapalhar, é que fiquei muito preocupado — pode sair um minutinho?",
        },
    },
}


def fallback_preview_script(
    *,
    gender: str,
    age: str,
    voice: str,
    language: VoiceLanguage,
    caller_name: str | None = None,
    motivation: str | None = None,
) -> str:
    """Deterministic age-, emotion-, and language-aware fallback preview script."""
    _ = normalize_gender(gender)
    a = normalize_age(age)
    e = normalize_voice_emotion(voice)
    if e not in ("PANICKED", "RUSHED", "FRANTIC", "URGENT", "WORRIED"):
        e = "URGENT"
    lang_scripts = _FALLBACK_PREVIEW_SCRIPTS.get(language.value) or _FALLBACK_PREVIEW_SCRIPTS["en"]
    age_scripts = lang_scripts.get(a) or lang_scripts["30S"]
    base = age_scripts.get(e, age_scripts["URGENT"])

    clean_motivation = (motivation or "").strip()
    if clean_motivation and language == VoiceLanguage.EN:
        snippet = clean_motivation.rstrip(".!?")[:110]
        if e in ("PANICKED", "FRANTIC"):
            return f"Pick up — {snippet}, I need you outside right now!"
        if e == "RUSHED":
            return f"Hey, quick — {snippet}, come out for two minutes!"
        if e == "WORRIED":
            return f"Hey... sorry to bother you, {snippet} — can you step outside?"
        return f"Sorry to interrupt — {snippet}, can you step out right now?"
    return base


# ---------------------------------------------------------------------------
# Gemini Caller Motivation / Direction Suggestion Prompt & Fallback Pool
# ---------------------------------------------------------------------------

_AGE_SCENARIO_ANCHORS: dict[str, str] = {
    "20S": "roommate lockout, melting groceries, car battery died nearby, misplaced keys, delivery outside, friend stuck in the rain",
    "30S": "coworker urgent handoff, courier waiting downstairs, apartment pipe/package issue, partner locked out, car towed warning",
    "40S": "client presentation crisis, urgent team sign-off, school/family pickup hiccup, contractor at the door, neighbor house alert",
    "50S+": "parent needing quick help at home, family pet mischief, plumber/locksmith arrival, airport pickup mix-up, spare-key emergency",
}

_FALLBACK_MOTIVATIONS: dict[str, dict[str, list[str]]] = {
    "20S": {
        "PANICKED": [
            "Locked myself out in pajamas with melting groceries — come let me in right now",
            "My car just died two blocks away in the rain — need you to come jump-start it now",
            "Kitchen sink pipe just popped loose and water is everywhere — get over here fast",
        ],
        "RUSHED": [
            "Double-parked downstairs with your boxes — come out for two minutes before I get ticketed",
            "Boarding gate just changed and I left my charger at yours — step out right now",
            "Grabbed your spare keys by mistake and my train leaves in five minutes — meet me outside",
        ],
        "FRANTIC": [
            "Dropped my phone in a puddle and the Uber cancelled — I'm stranded around the corner, come out",
            "Smoke alarm won't stop screaming from burnt toast and the landlord is walking up — help now",
            "Roommate locked the deadbolt from inside and won't wake up — I need the spare key immediately",
        ],
        "URGENT": [
            "Landlord showed up unannounced for an inspection — need you on the line right now",
            "Group project file corrupted ten minutes before submission — step outside so we can fix it",
            "Package with your ID signature is going back to the depot in five minutes — come down now",
        ],
        "WORRIED": [
            "My car started making a loud grinding noise two streets away — can you step out and help?",
            "Think I left the stove on before leaving the apartment — please step out so we can check",
            "Got an uneasy feeling walking back alone in the dark — stay on the line and meet me outside",
        ],
    },
    "30S": {
        "PANICKED": [
            "My bike got boxed in and the parking garage gate is locking in five minutes — need your badge now",
            "Coffee spilled across the shared client laptop right before the demo — step out immediately",
            "Locked myself on the balcony while the soup is still simmering — come over right now",
        ],
        "RUSHED": [
            "Downstairs with the heavy furniture delivery — driver only gives us five minutes to sign",
            "Outside your building with the spare keys you needed — come grab them before my train leaves",
            "In a cab circling the block with your passport — step out to the curb right now",
        ],
        "FRANTIC": [
            "Production deploy just failed and nobody else has the rollback key — get on this call now",
            "Building water shutoff starts in ten minutes and our hallway valve is leaking — come now",
            "Catering van went to the wrong address with the entire event order — step outside immediately",
        ],
        "URGENT": [
            "Client deck broke right before the board review — need you on a quick call in five minutes",
            "Property manager needs your verbal confirmation right now or the repair gets pushed a month",
            "Courier won't release your registered legal envelope without you downstairs in two minutes",
        ],
        "WORRIED": [
            "Saw a strange maintenance notice taped to our apartment door — can you step out so we talk?",
            "The dog slipped past the gate into the courtyard — can you come help me coax him back?",
            "Got a weird fraud alert on our shared booking — please step outside for a quick minute",
        ],
    },
    "40S": {
        "PANICKED": [
            "The client moved the executive pitch up by an hour and the slides won't open — step out now",
            "Basement sump pump just tripped during the storm — need you home immediately",
            "Locked the car with the engine running and my bag inside two blocks away — come help now",
        ],
        "RUSHED": [
            "Standing outside the main entrance with the signed contracts — I only have three minutes",
            "Contractor showed up early and leaves in ten minutes if nobody unlocks the garage — step out",
            "Double-parked out front with your dry cleaning and laptop bag — come grab them quickly",
        ],
        "FRANTIC": [
            "The live server went down mid-demo and finance is demanding answers right now — step outside",
            "Garage door jammed halfway open right before the downpour — drop everything and come help",
            "Keynote speaker cancelled last minute and the host needs your sign-off immediately",
        ],
        "URGENT": [
            "VP just asked for final approval on the budget sheet — need you on the line immediately",
            "Building security flagged an issue with your parked car — step outside and move it now",
            "Legal needs a two-minute verbal confirmation before the 5 PM filing deadline closes",
        ],
        "WORRIED": [
            "The roof repair crew found a leak above the hallway — could you step outside so we decide?",
            "Neighbor called saying our alarm panel keeps beeping — can you step out for two minutes?",
            "Car warning light just came on halfway back — could you step outside and talk me through it?",
        ],
    },
    "50S+": {
        "PANICKED": [
            "Dog ate something off the kitchen counter — I need you to come over right now",
            "The kitchen faucet handle snapped off and water is spraying everywhere — come help immediately",
            "Locked myself out on the porch without my coat or house keys — please come right away",
        ],
        "RUSHED": [
            "Parked right out front with the groceries and homemade food — come down before I get towed",
            "Driver dropped me early at the station and my bags are too heavy — meet me outside now",
            "Plumber finally arrived two hours early and won't wait more than five minutes — come out",
        ],
        "FRANTIC": [
            "Power breaker tripped across half the house and the freezer is defrosting — come over now",
            "The dog bolted out the front gate toward the park — I need you outside helping me right now",
            "Flight check-in closes soon and I cannot find the printed booking folder — step out immediately",
        ],
        "URGENT": [
            "The technician is at the house and needs your approval on the boiler switch right now",
            "I need your help sorting out an urgent bank verification call — please step outside now",
            "Delivery truck is blocking the driveway and needs your signature right this minute",
        ],
        "WORRIED": [
            "Dog has been acting strange since getting into the pantry — could you step outside for a minute?",
            "Heard a loud thump in the attic and the lights flickered — I'm worried, can you talk quickly?",
            "Got an unexpected letter from the building office — I'm a bit anxious, step out for a sec?",
        ],
    },
}


def build_motivation_suggestion_prompt(
    *,
    gender: str,
    age: str,
    voice: str,
    language: VoiceLanguage = VoiceLanguage.EN,
    caller_name: str | None = None,
    previous_motivations: list[str] | None = None,
) -> tuple[str, str]:
    """Build (system_prompt, user_prompt) for Gemini to invent a persona-matched escape motivation."""
    g = normalize_gender(gender)
    a = normalize_age(age)
    e = normalize_voice_emotion(voice)
    lang_name = _LANGUAGE_DISPLAY_NAMES.get(language.value, "English")

    gender_desc = _GENDER_VOICE_GUIDANCE[g]
    age_desc = _AGE_VOICE_GUIDANCE[a]
    emotion_desc = _EMOTION_VOICE_GUIDANCE.get(e, _EMOTION_VOICE_GUIDANCE["URGENT"])
    anchors = _AGE_SCENARIO_ANCHORS.get(a, _AGE_SCENARIO_ANCHORS["30S"])

    system_prompt = (
        "You craft crisp, hyper-believable escape-call caller motivations/directions for a realistic phone-call app. "
        f"Respond strictly in {lang_name}. "
        "Output ONE short, punchy motivation sentence (10 to 20 words) describing why this caller urgently needs "
        "the user to step outside right now. "
        "Tailor the situation tightly to the caller's gender, age group, and emotional tone. "
        "Keep it socially believable everyday urgency — NEVER invent real medical emergencies, violence, police, or 112/911 crises. "
        "Output ONLY the plain motivation text: no quotation marks, no markdown, no bullets, no labels, no emojis."
    )

    clean_name = (caller_name or "").strip()
    lines = [
        f"Caller profile: {gender_desc}, {age_desc}.",
        f"Voice emotion: {emotion_desc}.",
        f"Age-authentic inspiration themes (invent something fresh, not cliché): {anchors}.",
    ]
    if clean_name:
        lines.append(f"Caller name/relationship: {clean_name}.")

    clean_prev = [m.strip() for m in (previous_motivations or []) if m and m.strip()][:8]
    if clean_prev:
        avoid_block = " | ".join(clean_prev)
        lines.append(
            f"IMPORTANT — The user already saw and rejected these motivations, so invent a COMPLETELY DIFFERENT "
            f"scenario and topic (do NOT reuse the same problem or phrasing): {avoid_block}"
        )
    lines.append("Write one fresh, vivid motivation/direction now:")
    return system_prompt, "\n".join(lines)


def sanitize_motivation_text(raw_text: str) -> str:
    """Clean Gemini motivation suggestion into a single concise editor-ready direction."""
    cleaned = sanitize_spoken_script(raw_text)
    if len(cleaned) > 240:
        cleaned = cleaned[:240].rsplit(" ", 1)[0].rstrip(",;:-")
    return cleaned


def fallback_motivation_suggestion(
    *,
    gender: str,
    age: str,
    voice: str,
    previous_motivations: list[str] | None = None,
) -> str:
    """Return a deterministic age- & emotion-matched fallback motivation avoiding recent picks."""
    _ = normalize_gender(gender)
    a = normalize_age(age)
    e = normalize_voice_emotion(voice)
    if e not in ("PANICKED", "RUSHED", "FRANTIC", "URGENT", "WORRIED"):
        e = "URGENT"

    age_map = _FALLBACK_MOTIVATIONS.get(a) or _FALLBACK_MOTIVATIONS["30S"]
    pool = age_map.get(e) or age_map["URGENT"]
    seen = {m.strip().lower() for m in (previous_motivations or []) if m and m.strip()}
    for candidate in pool:
        if candidate.strip().lower() not in seen:
            return candidate
    # Rotate across remaining pool items if all were seen.
    return pool[len(seen) % len(pool)]


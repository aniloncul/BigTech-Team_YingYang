from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from app.domain.entities import Persona, VoiceLanguage
from app.domain.ports import SearchResult

# ---------------------------------------------------------------------------
# Gradium TTS Voice Personalization Matrix, Psycholinguistic Speech Engine,
# and Gradium Prosody Shaper
#
# All voice_ids below are live-verified against Gradium's 1,435-voice catalog
# (`GET /api/voices/?include_catalog=true`) across all 5 supported languages
# (en, de, fr, es, pt) with:
# - Strict age-bucket alignment (`20S` -> Young Adult, `30S` -> Young Adult /
#   agile Middle-age, `40S` -> resonant authoritative Middle-age, `50S+` ->
#   100% genuine Older Adult across every language and gender)
# - Clean standard locales per language (en-us/en-gb, de-de, fr-fr, es-es/es-mx,
#   pt-br/pt-pt)
# - Distinct Gender × Age speakers for every emotion, casting genuine fearful /
#   startled / concerned / intense / authoritative / warm voices where available
# ---------------------------------------------------------------------------

SUPPORTED_LANGUAGES: tuple[str, ...] = ("en", "de", "fr", "pt", "es")

_VOICE_CATALOG: dict[str, dict[str, dict[str, dict[str, str]]]] = {
    "en": {
        "FEMALE": {
            "20S": {
                "default": "u2Lg0IOq1GrwuVgT",   # Kendall — Young Adult en-us, sparky crisp attack, brisk drive
                "PANICKED": "zizlEK8ZWwIygjJN",  # Kinsley — Young Adult en-us, high forward energy, pitch climbs hard
                "FRANTIC": "WWqu8HMRhVJTxkzI",   # Brynn — Young Adult en-us, crisp attack, high forward energy
                "RUSHED": "u2Lg0IOq1GrwuVgT",    # Kendall — Young Adult en-us, brisk rhythmic drive
                "URGENT": "waEv2YE3JIninLcn",    # Tilda — Young Adult en-gb, punchy close high energy, decisive close
                "WORRIED": "22YWyuFACaMHsPh5",   # Alyssa — Young Adult en-us, nervous colleague persona, relatable
            },
            "30S": {
                "default": "Tlp11Ya34Q22gf67",   # Nora — Middle-age en-us telephony, crisp quick tight sentences
                "PANICKED": "aq7ltaIQ6ZJUY0jR",  # Haley — Middle-age en-us, confident high-energy empathic
                "FRANTIC": "vtG8ddh4IN32Otad",   # Quinn — Middle-age en-us, snappy contemporary high-energy
                "RUSHED": "6PWnV0Nq4wu7RVBT",    # Maeve — Middle-age en-gb, sparky attentive fast efficient
                "URGENT": "ru5NfxcQb-xjB2ov",    # Sloane — Middle-age en-us, dynamic direct poised
                "WORRIED": "KRo-uwfno-KcEgBM",   # Abigail — Middle-age en-us, Friendly/Sad/empathic warm airy
            },
            "40S": {
                "default": "mn5sS7D8kYKETZXA",   # Samantha — Middle-age en-us, authoritative managerial
                "PANICKED": "SG3KnxbSOkkrY097",  # Lauren — Middle-age en-us, assertive punchy high-presence
                "FRANTIC": "2H4HY2CBNyJHBCrP",   # Christina — Middle-age en-us, low-pitched intense efficiency
                "RUSHED": "nGzMHMPAWGaJFHOo",    # Delia — Middle-age en-us telephony, low grounded quick to the point
                "URGENT": "mn5sS7D8kYKETZXA",    # Samantha — Middle-age en-us, authoritative managerial
                "WORRIED": "7c5UOKm7AiBgJADg",   # Holly — Middle-age en-us telephony, mature warm reassuring
            },
            "50S+": {
                "default": "3SSLMXI3XGYTAilZ",   # Marguerite — Older Adult en-us, low resonant chest weight
                "PANICKED": "bFBl0xwLSTBcnMbL",  # Darlene — Older Adult en-us, diction survives raised speed
                "FRANTIC": "3kcyRn3zOtdObedM",   # Nadia — Older Adult en-us, low resonant chest weight
                "RUSHED": "uU3lgnoxGq0YKKOc",    # Georgina — Older Adult en-us, deep grounded firm
                "URGENT": "yJOsBgLhjTz8MwfM",    # Maren — Older Adult en-us, quiet authority velvety low
                "WORRIED": "3SSLMXI3XGYTAilZ",   # Marguerite — Older Adult en-us, warm resonant chest weight
            },
        },
        "MALE": {
            "20S": {
                "default": "MN2jY0QkKNTotWVi",   # Cole — Young Adult en-us, close brisk rhythm decisive attack
                "PANICKED": "MN2jY0QkKNTotWVi",  # Cole — Young Adult en-us, intense front-of-mix urgent drive
                "FRANTIC": "uUlN86YI4MJlyD9Q",   # Zane — Young Adult en-us, punchy forward energy sharp lift/drop
                "RUSHED": "LMDIYE0Oa377Qh6Z",    # Easton — Young Adult en-us, punchy close-in crisp attack
                "URGENT": "d9XCyhjo4JhkHF1d",    # Miles — Young Adult en-us, resonant decisive dynamic range
                "WORRIED": "hwprodc3f12s0000",   # Wulfric — Young Adult en-us, Concerned/Fearful soft close breathy
            },
            "30S": {
                "default": "yk2FCQroF3f6O5Zg",   # Harvey — Middle-age en-gb, firm presence brisk efficiency
                "PANICKED": "q2JpQkv5MYOWr65C",  # Tate — Young Adult en-us, fuller decisive high forward energy
                "FRANTIC": "NjT5x5PL7RW8MAER",   # Caspar — Young Adult en-gb, firm low-set hard consonant edges
                "RUSHED": "dME3IWyZBvmh1n1q",    # Toby — Middle-age en-gb, sparky fast efficient
                "URGENT": "r2sIQdqqoqgRJuXw",    # Marcus — Middle-age en-us telephony, high-energy resonant conviction
                "WORRIED": "YyKcxPG7iIgS3jsK",   # Hugh — Middle-age en-gb, soft close airy lively pitch movement
            },
            "40S": {
                "default": "3jUdJyOi9pgbxBTK",   # Arthur — Middle-age en-us, deep serious assertive professional
                "PANICKED": "_6Aslh2DxfmnRLmP",  # Russell — Middle-age en-us telephony, high-energy pushing intensity
                "FRANTIC": "_6Aslh2DxfmnRLmP",   # Russell — Middle-age en-us telephony, intense urgent push
                "RUSHED": "qIxlZ7Ei8KvWlyQH",    # Preston — Middle-age en-us, trim focused low-set core clean edges
                "URGENT": "3jUdJyOi9pgbxBTK",    # Arthur — Middle-age en-us, deep serious assertive
                "WORRIED": "nlYB3lceu4gwj9Eu",   # Graham — Middle-age en-us telephony, deep resonant grounded
            },
            "50S+": {
                "default": "-0MuXG9RcCsuSVtb",   # Austin — Older Adult en-us, rough-textured kind grandpa
                "PANICKED": "074kRrf35NKfZhQu",  # Travis — Older Adult en-us, diction survives raised playback speed
                "FRANTIC": "GeTxb8X94bqmapu0",   # Barrett — Older Adult en-us, grounded low survives raised speed
                "RUSHED": "bBzoOvGL8HCPdgdi",    # Fergus — Older Adult en-gb, diction survives being sped up
                "URGENT": "2rvLkgYrTjtRKncj",    # Warren — Older Adult en-us, chest-deep authoritative resonance
                "WORRIED": "-0MuXG9RcCsuSVtb",   # Austin — Older Adult en-us, warm rough-textured mature
            },
        },
        "NEUTRAL": {
            "20S": {
                "default": "aW5dxfdkzIFCIdXc",   # Sarah — Young Adult en-us Neutral, clear precise
                "PANICKED": "X3uOwLOo7YjPWBKv",  # Jude — Young Adult en-gb, forward close-miked crisp brisk snap
                "FRANTIC": "X3uOwLOo7YjPWBKv",   # Jude — Young Adult en-gb, brisk dynamic snap
                "RUSHED": "aW5dxfdkzIFCIdXc",    # Sarah — Young Adult en-us Neutral
                "URGENT": "aW5dxfdkzIFCIdXc",    # Sarah — Young Adult en-us Neutral
                "WORRIED": "kr-Om35JRqmA3Hzq",   # Olivia — Young Adult en-us, warm low-mid neutral timbre
            },
            "30S": {
                "default": "MQC0U1yWvZXrppaF",   # Kelsey — Middle-age en-us Neutral, balanced everyday mid-range
                "PANICKED": "7aEKz4P1ogZ0UsRP",  # Riley — Middle-age en-us, sporty bright high-energy
                "FRANTIC": "7aEKz4P1ogZ0UsRP",   # Riley — Middle-age en-us, high-energy
                "RUSHED": "MQC0U1yWvZXrppaF",    # Kelsey — Middle-age en-us Neutral
                "URGENT": "MQC0U1yWvZXrppaF",    # Kelsey — Middle-age en-us Neutral
                "WORRIED": "bXwrkHhURL1VFJdG",   # Hadley — Middle-age en-us, settled even-toned kind
            },
            "40S": {
                "default": "dEcrv3B8XGHoox2_",   # Rachel — Middle-age en-gb, warm low-pitched balanced
                "PANICKED": "6MFfc37kq0sBjBjy",  # Sterling — Middle-age en-us telephony, energetic dramatic flair
                "FRANTIC": "6MFfc37kq0sBjBjy",   # Sterling — Middle-age en-us telephony, dramatic energy
                "RUSHED": "zUCxzrOrugTSis03",    # Edwin — Middle-age en-gb, efficient firm tidy articulation
                "URGENT": "dEcrv3B8XGHoox2_",    # Rachel — Middle-age en-gb, low-pitched balanced
                "WORRIED": "bwRhQrJel4IuvxLF",   # Desmond — Middle-age en-us, deliberate thoughtful pitch flow
            },
            "50S+": {
                "default": "xgQ59E3Uz5FWK1Nf",   # Delphina — Older Adult en-us, Neutral/empathic chest resonance
                "PANICKED": "JSrx8JRzwZ7ZmFGI",  # Roland — Older Adult en-us, Neutral/empathic resonant
                "FRANTIC": "JSrx8JRzwZ7ZmFGI",   # Roland — Older Adult en-us
                "RUSHED": "JSrx8JRzwZ7ZmFGI",    # Roland — Older Adult en-us
                "URGENT": "xgQ59E3Uz5FWK1Nf",    # Delphina — Older Adult en-us, Neutral/empathic
                "WORRIED": "xgQ59E3Uz5FWK1Nf",   # Delphina — Older Adult en-us, settled reassuring
            },
        },
    },
    "de": {
        "FEMALE": {
            "20S": {
                "default": "Adoh4wA9tp5QXJi9",   # Svea — Young Adult de-de, sparky clean edges brisk rhythm
                "PANICKED": "622FgavU4LQG2MyT",  # Leona — Young Adult de-de, forward close-miked sharp lift/drop
                "FRANTIC": "MOrDPn052KUlnKXk",   # Lotta — Young Adult de-de, high forward energy crisp attack
                "RUSHED": "Adoh4wA9tp5QXJi9",    # Svea — Young Adult de-de, sparky brisk rhythm
                "URGENT": "HrcuhmeUxFSw8wjv",    # Finja — Young Adult de-de, punchy close clean attack decisive
                "WORRIED": "aBNlTApBeOlVKa23",   # Lorena — Young Adult de-de, warm gentle caring big-sister tone
            },
            "30S": {
                "default": "p6Uutkyi3j2iNAUu",   # Annika — Middle-age de-de telephony, sparky attentive fast
                "PANICKED": "SqFfhmAgR2XdN83R",  # Svenja — Middle-age de-de, upbeat infectious high energy
                "FRANTIC": "fJDF4lEH590XplFv",   # Michelle — Middle-age de-de, high energy
                "RUSHED": "p6Uutkyi3j2iNAUu",    # Annika — Middle-age de-de telephony, fast efficient
                "URGENT": "gDDVnu409clkBLjo",    # Greta — Middle-age de-de telephony, crisp short purposeful
                "WORRIED": "FRTqjB2TL-Ix9GXW",   # Julia — Middle-age de-de, relatable warm conversational
            },
            "40S": {
                "default": "bauuigqCZbJFfk5q",   # Melanie — Middle-age de-de, professional deep perspective
                "PANICKED": "KTGOT2zKx4qk7BbF",  # Carlotta — Middle-age de-de, lively grainy lower notes
                "FRANTIC": "KTGOT2zKx4qk7BbF",   # Carlotta — Middle-age de-de, grainy lively
                "RUSHED": "SH7XnSY3ruE6u55B",    # Carla — Middle-age de-de, tidy short sentences
                "URGENT": "bauuigqCZbJFfk5q",    # Melanie — Middle-age de-de, deep professional
                "WORRIED": "ApPgTz3nMHOsWxhK",   # Sarah — Middle-age de-de, warm low-pitched close confidant
            },
            "50S+": {
                "default": "gfHyQutBkCCfjCfk",   # Heike — Older Adult de-de, low resonant chest weight
                "PANICKED": "TN3yfPgyg95vGlBp",  # Britta — Older Adult de-de, deep settled survives raised speed
                "FRANTIC": "TN3yfPgyg95vGlBp",   # Britta — Older Adult de-de, holds diction at speed
                "RUSHED": "TN3yfPgyg95vGlBp",    # Britta — Older Adult de-de, holds diction at raised speed
                "URGENT": "ScQVrk315n2dppRj",    # Birgit — Older Adult de-de, settled deep quiet authority
                "WORRIED": "McoCW1N82oJr7PrZ",   # Kerstin — Older Adult de-de, velvety low reassuring breath
            },
        },
        "MALE": {
            "20S": {
                "default": "R3uU1GTAZJotUhUs",   # Mika — Young Adult de-de, punchy resonant core snap
                "PANICKED": "OroK3FSJdoqUAKdQ",  # Lennard — Young Adult de-de, forward close-miked pitch lift/drop
                "FRANTIC": "Xn9xDzqSSr4xGTNg",   # Mirko — Young Adult de-de, punchy hard edges decisive drop
                "RUSHED": "R3uU1GTAZJotUhUs",    # Mika — Young Adult de-de, punchy to the point
                "URGENT": "Xn9xDzqSSr4xGTNg",    # Mirko — Young Adult de-de, punchy decisive
                "WORRIED": "5qR8zYpVfe4BpilC",   # Till — Young Adult de-de, open personal sincere
            },
            "30S": {
                "default": "Kf5m22mROozoMWj3",   # Mats — Middle-age de-de, sparky attentive fast efficient
                "PANICKED": "lbpBQTVCOcOHJ5zS",  # Erik — Middle-age de-de, high energy urgent drive
                "FRANTIC": "lbpBQTVCOcOHJ5zS",   # Erik — Middle-age de-de, high energy
                "RUSHED": "SKaMrKh4pNVD5dLg",    # Arne — Middle-age de-de telephony, quick off the mark direct
                "URGENT": "SKaMrKh4pNVD5dLg",    # Arne — Middle-age de-de telephony, direct nothing decorative
                "WORRIED": "hiWKdsc3Lvgt91t3",   # Malte — Middle-age de-de telephony, rounded warm gentle
            },
            "40S": {
                "default": "fTETn2OlOrVeONYO",   # Torben — Middle-age de-de telephony, deep resonant firm
                "PANICKED": "RPw-aWdY8NBiIWeg",  # Jannik — Middle-age de-de, resonant intense authoritative
                "FRANTIC": "RPw-aWdY8NBiIWeg",   # Jannik — Middle-age de-de, resonant intense drive
                "RUSHED": "5UkFVe2B8OqLo-5R",    # Lukas — Middle-age de-de, low-pitched seasoned expert
                "URGENT": "fTETn2OlOrVeONYO",    # Torben — Middle-age de-de telephony, deep resonant firm
                "WORRIED": "IIZIkBSZAmb9nFZb",   # Moritz — Middle-age de-de, clear low-pitched smooth measured
            },
            "50S+": {
                "default": "KEMqb7dQlTCAEUx6",   # Sebastian — Older Adult de-de, mature grandfatherly resonance
                "PANICKED": "YJxNTqJgsKbnblIz",  # Rainer — Older Adult de-de, low chest weight firm resolve
                "FRANTIC": "R3TLuCf17wcgHgkG",   # Mattis — Older Adult de-de, settled deep resonant weight
                "RUSHED": "YJxNTqJgsKbnblIz",    # Rainer — Older Adult de-de, firm crisp resolve
                "URGENT": "MCSNSZxLREFxbQUY",    # Konrad — Older Adult de-de, low resonant steady authority
                "WORRIED": "IqHDfUodQV3pmWGQ",   # Gerrit — Older Adult de-de, velvety chest reassuring
            },
        },
        "NEUTRAL": {
            "20S": {
                "default": "sxMOxvQIwlDTDyza",   # Lennart — Young Adult de-de, lively forward crisp attack
                "WORRIED": "MxhgvuHuUER7qjmL",   # Jule — Young Adult de-de, airy lift softens when personal
            },
            "30S": {
                "default": "Cw79FL0p0J6UM9El",   # Marcel — Middle-age de-de Neutral, balanced clear
                "WORRIED": "D8iRHK1qJhqfE00v",   # Anna — Middle-age de-de Neutral, balanced airy empathic
            },
            "40S": {
                "default": "AEJ61XaIaRill4cJ",   # Katharina — Middle-age de-de Neutral, steady low-pitched
                "WORRIED": "6tFmjkrmrdhO2bXV",   # Jonas — Middle-age de-de, warm contemplative
            },
            "50S+": {
                "default": "bNIsaleqsPU3P5FB",   # Mareike — Older Adult de-de, Neutral chest-resonant firm close
                "WORRIED": "k8jmEIMLbXiFVrA9",   # Matthias — Older Adult de-de, settled deep warm
            },
        },
    },
    "fr": {
        "FEMALE": {
            "20S": {
                "default": "GY46MixCewaCBxXN",   # Maëline — Young Adult fr-fr, forward close crisp punchy lift
                "PANICKED": "D4kvVcwAL2B4qI6n",  # Lucie — Young Adult fr-fr, high-energy sparky dynamic lift/drop
                "FRANTIC": "PAxZXGDx7UbNaoJ0",   # Maëlle — Young Adult fr-fr, punchy forward crisp attack
                "RUSHED": "s048cR1l2Jmu4k3B",    # Maëlys — Young Adult fr-fr telephony, energetic to-the-point
                "URGENT": "ImBVnxSeLsdCfNIV",    # Anaïs — Young Adult fr-fr, distinctive sharp tone
                "WORRIED": "smgkb5Aw3w8BQLTi",   # Lucile — Young Adult fr-fr, rounded close sincere dynamic
            },
            "30S": {
                "default": "6oIkS98REoVZ1dEw",   # Apolline — Middle-age fr-fr, sparky attentive fast efficient
                "PANICKED": "jBULVCDhf05tOJN5",  # Romane — Middle-age fr-fr, confident upbeat high energy
                "FRANTIC": "FchWfJlI2jr27eUg",   # Romy — Middle-age fr-fr, high-energy dynamic peer-to-peer
                "RUSHED": "pkd14k7C5fDFWB7y",    # Armelle — Middle-age fr-fr, lighter pitch quick precise
                "URGENT": "2AtP1urAQkZaeI2U",    # Pauline — Middle-age fr-fr, articulate serious commanding
                "WORRIED": "TUk4X11S6UytB3G6",   # Orianne — Middle-age fr-fr telephony, airy sincere apology
            },
            "40S": {
                "default": "zba0owtqy4Gnewn9",   # Élodie — Middle-age fr-fr, confident authoritative
                "PANICKED": "QkmUhBH4hIV2_BkY",  # Julie — Middle-age fr-fr, Confident/Sad/empathic emotional depth
                "FRANTIC": "QY_BJKHMElKDO12-",   # Léa — Middle-age fr-fr, crisp formal urgency
                "RUSHED": "0fvH6XAKvA748v2v",    # Tiphaine — Middle-age fr-fr, low-set crisp consonants
                "URGENT": "zba0owtqy4Gnewn9",    # Élodie — Middle-age fr-fr, confident authoritative
                "WORRIED": "fTtFWGZZPge8OHrP",   # Esmée — Middle-age fr-fr, soft grainy intimate
            },
            "50S+": {
                "default": "oG9P9sNiiGi4LVMh",   # Sylvie — Older Adult fr-fr, settled weighted velvety low
                "PANICKED": "Vvakv7iWZCUrBooR",  # Hélène — Older Adult fr-fr, deep resonant survives raised speed
                "FRANTIC": "Vvakv7iWZCUrBooR",   # Hélène — Older Adult fr-fr, holds diction at speed
                "RUSHED": "Vvakv7iWZCUrBooR",    # Hélène — Older Adult fr-fr, holds diction at speed
                "URGENT": "wdpWBtcPIzpNd1vo",    # Ombeline — Older Adult fr-fr, low chest-resonant definite fall
                "WORRIED": "oG9P9sNiiGi4LVMh",   # Sylvie — Older Adult fr-fr, reassuring velvety
            },
        },
        "MALE": {
            "20S": {
                "default": "QkKq3LWeFHokoz2B",   # Tristan — Young Adult fr-fr, crisp attack quick rhythmic
                "PANICKED": "LRTVKCpx5AZnUvXn",  # Corentin — Young Adult fr-fr, lively close pitch swings punchy
                "FRANTIC": "2Gu1jx20HUBF1Azm",   # Tanguy — Young Adult fr-fr, close forward sharp consonants
                "RUSHED": "QkKq3LWeFHokoz2B",    # Tristan — Young Adult fr-fr, quick rhythmic phrasing
                "URGENT": "2Gu1jx20HUBF1Azm",    # Tanguy — Young Adult fr-fr, sharp decisive punch
                "WORRIED": "LQbwsamNnqJacbX2",   # Hadrien — Young Adult fr-fr, rounded dynamic swing sincere
            },
            "30S": {
                "default": "F7Iib4MAyHIRed0x",   # Armand — Middle-age fr-fr telephony, crisp resonant brisk
                "PANICKED": "25AzBFyp6svYnJsj",  # Damien — Middle-age fr-fr telephony, excited/Serious intense
                "FRANTIC": "25AzBFyp6svYnJsj",   # Damien — Middle-age fr-fr telephony, intense conviction
                "RUSHED": "zUZZyO5dnCURpUJZ",    # Sacha — Middle-age fr-fr, energetic punchy news-brief pace
                "URGENT": "biuhvu17TxVKOcyy",    # Marius — Middle-age fr-fr, energetic poised closer
                "WORRIED": "Hdf5cdfaGrLDTD63",   # Dylan — Middle-age fr-fr, Sad/empathic sincere emotional warmth
            },
            "40S": {
                "default": "D-IpHY1UI0iX9xQD",   # Mathieu — Middle-age fr-fr, assertive energetic executive
                "PANICKED": "hx1RAC4Lqd9xyTAr",  # Antoine — Middle-age fr-fr, gritty intense confident
                "FRANTIC": "hx1RAC4Lqd9xyTAr",   # Antoine — Middle-age fr-fr, gritty intense
                "RUSHED": "aXMVwiUhITMrwPzd",    # Arnaud — Middle-age fr-fr, low firm quick to the point
                "URGENT": "D-IpHY1UI0iX9xQD",    # Mathieu — Middle-age fr-fr, assertive executive
                "WORRIED": "IB53xJtufx1sbfbt",   # Kévin — Middle-age fr-fr, Sad/empathic emotional depth
            },
            "50S+": {
                "default": "eK2ir1QAJx7JQP8g",   # Aurèle — Older Adult fr-fr, resonant deep velvety
                "PANICKED": "b4EdGwSUj6U1Fx5a",  # Ludovic — Older Adult fr-fr, low settled survives raised speed
                "FRANTIC": "b4EdGwSUj6U1Fx5a",   # Ludovic — Older Adult fr-fr, holds diction at speed
                "RUSHED": "n9N4otzkrLxtSB9X",    # Grégoire — Older Adult fr-fr, weighted firm fall
                "URGENT": "krFxQ27TgXatZYfc",    # Lionel — Older Adult fr-fr, deep chest steady authority
                "WORRIED": "edEpWsyyWAhJiHeu",   # Thibault — Older Adult fr-fr, low chest-resonant reassuring
            },
        },
        "NEUTRAL": {
            "20S": {
                "default": "L6OaiBybqikfCBk0",   # Manu — Young Adult fr-fr, low-mid smooth neutral
                "URGENT": "YE0-JPiElafJrZaC",    # Océane — Young Adult fr-fr Neutral, polished precise
            },
            "30S": {
                "default": "1VAVLmmbQFDw7TMn",   # Claude — Middle-age fr-fr (Neutral gender), warm trustworthy
                "FRANTIC": "w9V1722uEmTkWqnR",   # Camille — Middle-age fr-fr Neutral/excited
            },
            "40S": {
                "default": "twLGV8mrH_ycNpUn",   # Clément — Middle-age fr-fr, Confident/Sad/empathic appeals
                "URGENT": "d1HpinVF79zaGnJY",    # Sidonie — Middle-age fr-fr, grounded mid-range functional
            },
            "50S+": {
                "default": "SPGCVTYX5xq95Gzh",   # Séverine — Older Adult fr-fr, Neutral/empathic weighted resonant
                "WORRIED": "nikyyLO66gxD7MkY",   # Corinne — Older Adult fr-fr, low chest reassuring
            },
        },
    },
    "es": {
        "FEMALE": {
            "20S": {
                "default": "kc0dfFr5lzUohs21",   # Elsa — Young Adult es-es, crisp attack brisk rhythm
                "PANICKED": "uKnRM629eUxqhwXL",  # Claudia — Young Adult es-es, lifted energy punchy drop/spring
                "FRANTIC": "evfxKSxpDIhmsNoq",   # Danae — Young Adult es-mx, sparky punchy brisk rhythm
                "RUSHED": "u2UscyAnHilpiwmf",    # Alba — Young Adult es-es telephony, lively sparky to the point
                "URGENT": "Sx8m6WdXBG06zwZT",    # Rebeca — Young Adult es-mx, fuller grounded hard edges
                "WORRIED": "iTQW2xFICXk8riV4",   # Vera — Young Adult es-es telephony, expressive soft empathic
            },
            "30S": {
                "default": "m3lIeODdTQ3bOh4z",   # Vega — Middle-age es-es, sparky attentive fast efficient
                "PANICKED": "7F7WIQoyDt4P3PM5",  # Abril — Middle-age es-mx telephony, springy forward swings
                "FRANTIC": "9UogMEa01dHR9Xbc",   # Aitana — Middle-age es-es telephony, high infectious energy
                "RUSHED": "G60fQxW4ygKBAaCZ",    # Natalia — Middle-age es-es, crisp short to-the-point phrasing
                "URGENT": "s58clrg2fe0MO7Y-",    # Regina — Middle-age es-mx telephony, confident closer
                "WORRIED": "4701YgRXjkBcg6sL",   # Alicia — Middle-age es-es, rounded softly resonant sincere
            },
            "40S": {
                "default": "Y9V3TvtohhNPaW0v",   # Mariela — Middle-age es-mx, low grounded firm no-detour
                "PANICKED": "Bwl2KLUPxf82_ZaJ",  # Cristina — Middle-age es-mx, vibrant resonant expressive
                "FRANTIC": "3N1fUJeRJF2Z6cJV",   # Renata-Sol — Middle-age es-mx, crisp compact focused intense
                "RUSHED": "3N1fUJeRJF2Z6cJV",    # Renata-Sol — Middle-age es-mx, compact efficient
                "URGENT": "Y9V3TvtohhNPaW0v",    # Mariela — Middle-age es-mx, low grounded firm
                "WORRIED": "lPCVUcicz2XRaLE3",   # Sara — Middle-age es-es, warm clear empathetic
            },
            "50S+": {
                "default": "ZN6GlhWPVc38rlqd",   # Aurora — Older Adult es-es, low resonant chest weight
                "PANICKED": "KJpIQlbYrZPA4aLq",  # Azucena — Older Adult es-mx, weighted lower survives speed
                "FRANTIC": "33DowLRjVAoWriJ0",   # Alondra — Older Adult es-mx, lower range survives raised speed
                "RUSHED": "pF6YPR6LzAbxwLcB",    # Ainhoa — Older Adult es-es, calm authority survives speed
                "URGENT": "973OKd9zM5jrCo3j",    # Ariadna — Older Adult es-es, settled deep firm fall
                "WORRIED": "aTmWeARb5GKwOfno",   # Rosalba — Older Adult es-mx, low chest warm reassuring
            },
        },
        "MALE": {
            "20S": {
                "default": "PwgPEaweQILZdGc4",   # Nico — Young Adult es-mx, sparky brisk rhythm
                "PANICKED": "ax7dW1XB0eiMfHgO",  # Aldo — Young Adult es-mx, forward close crisp pitch climb/drop
                "FRANTIC": "tIjCgP8v3RY8UpgM",   # Borja — Young Adult es-es, resonant punchy driving read
                "RUSHED": "RSxMTuPivpT92O6X",    # Emir — Young Adult es-mx, crisp attack high forward drive
                "URGENT": "F05gqkzX7WhKVpSL",    # Lalo — Young Adult es-mx, fuller low end concise decisive
                "WORRIED": "6mEt7ef5mHYVyXyc",   # Ander — Young Adult es-es, lively dynamic swing
            },
            "30S": {
                "default": "sVLgzKMqaptUdaY8",   # Mateo — Middle-age es-es telephony, sparky attentive fast
                "PANICKED": "n7vovxcDTVG4gClo",  # Diego — Middle-age es-mx, lively expressive animated
                "FRANTIC": "jvPx8j8zLGQ3utZz",   # Marcos — Middle-age es-es telephony, high infectious energy
                "RUSHED": "q1otJ4kEVVMIgFqH",    # Joel — Middle-age es-mx telephony, quick on uptake crisp
                "URGENT": "tWll9uiMafMXfOGw",    # Emiliano — Middle-age es-mx, assured energetic
                "WORRIED": "FaLVVqpFQcDOtq45",   # Guillermo — Middle-age es-es, low resonant sincere apology
            },
            "40S": {
                "default": "R3L8t75ZEoZCPUA9",   # Daniel — Middle-age es-es, confident low-pitched commanding
                "PANICKED": "zdE2H9vw2vcMl_Pt",  # David — Middle-age es-mx, high energy dynamic
                "FRANTIC": "zdE2H9vw2vcMl_Pt",   # David — Middle-age es-mx, lively high energy
                "RUSHED": "qa2sngBnUS1YyW6o",    # Gael — Middle-age es-es, deep steady economical authoritative
                "URGENT": "R3L8t75ZEoZCPUA9",    # Daniel — Middle-age es-es, confident low-pitched
                "WORRIED": "G5HLUsQd659UtRe7",   # Ulises — Middle-age es-mx telephony, low resonant reassuring
            },
            "50S+": {
                "default": "7YWmqpaaCTxGoyRc",   # Marcial — Older Adult es-es, deep reassuring velvety
                "PANICKED": "Cf8davBfj0nvDyvT",  # Alan — Older Adult es-mx, weighted holds diction at speed
                "FRANTIC": "Cf8davBfj0nvDyvT",   # Alan — Older Adult es-mx, holds diction at speed
                "RUSHED": "9IVgvd4DfZcq9qtm",    # Raúl — Older Adult es-es, settled low authority
                "URGENT": "EttFEG1C64bU6J3t",    # Lucio — Older Adult es-es, low chest-resonant weighty
                "WORRIED": "C4x930l09K0444mp",   # Aurelio — Older Adult es-mx, deep warm reassuring
            },
        },
        "NEUTRAL": {
            "20S": {
                "default": "ynR4CAbXMiOv-vGC",   # Ana — Young Adult es-es, warm versatile
                "WORRIED": "h39kz1iyoymcjcqh",   # Alberto — Young Adult es-es, warm
            },
            "30S": {
                "default": "bPJkcQX6EVs0oDbL",   # Mario — Middle-age es-es, lighter quick crisp attentive
                "WORRIED": "EQcQFGkYfMn5YJgx",   # Nerea — Middle-age es-es telephony, rounded gentle
            },
            "40S": {
                "default": "aCWBiYUiQ4VwW8_b",   # Pablo — Middle-age es-es telephony, warm low-pitched authority
                "WORRIED": "yPxeHKlCzaHeKd_V",   # Carlos — Middle-age es-es, warm versatile
            },
            "50S+": {
                "default": "fE97ZAg6XnASr1yx",   # Gonzalo — Older Adult es-es, Neutral/empathic low resonant
                "WORRIED": "EbAayEW4OzX5Xj1S",   # Mariel — Older Adult es-mx, reassuring velvety
            },
        },
    },
    "pt": {
        "FEMALE": {
            "20S": {
                "default": "4joZGrgWRErQ77c5",   # Clarissa — Young Adult pt-br, sparky close crisp brisk rhythm
                "PANICKED": "KgC2Nqnjj48NUiyV",  # Manuela-Lu — Young Adult pt-br, bright/breathy breathless
                "FRANTIC": "FBYbtxWtOi6wTJi1",   # Melina — Young Adult pt-br, high forward energy drop/surge
                "RUSHED": "8rFCrrO8DZJyf75n",    # Giovana — Young Adult pt-br, sparky snaps fragments
                "URGENT": "WnI67oWMYqd3AZy0",    # Mafalda — Young Adult pt-pt, sparky brisk decisive snap
                "WORRIED": "gECb1KDJQpvJXl7B",   # Priscila — Young Adult pt-br, open sincere personal quiet
            },
            "30S": {
                "default": "ycGyxoEy9wLaX11R",   # Helena — Middle-age pt-br, sparky attentive fast efficient
                "PANICKED": "fd7e1fLVAAJzzs8P",  # Manuela — Middle-age pt-br telephony, high infectious energy
                "FRANTIC": "Du_Dcv4fgXBDdubR",   # Bruna — Middle-age pt-pt, high-pitched energetic
                "RUSHED": "f7BqL7YUhSc1VOdG",    # Rita — Middle-age pt-pt, quick on its feet crisp lift
                "URGENT": "gOc90Rjmv5CobHCj",    # Flávia — Middle-age pt-br, compact resonant crisp focused
                "WORRIED": "0X5DqQ2CzObnwtMH",   # Madalena — Middle-age pt-pt, rounded sincere apology
            },
            "40S": {
                "default": "K8mj96kYHMy8q3Hb",   # Débora — Middle-age pt-br, low-set resonant firm decisive
                "PANICKED": "5PM1Piip9PCbkEQZ",  # Catarina — Middle-age pt-pt, low grounded firm excited short
                "FRANTIC": "5PM1Piip9PCbkEQZ",   # Catarina — Middle-age pt-pt, low grounded firm no doubt
                "RUSHED": "TKQ3lIgX_bwyO1o1",    # Marta — Middle-age pt-pt, expressive clear conversational
                "URGENT": "K8mj96kYHMy8q3Hb",    # Débora — Middle-age pt-br, low-set firm decisive
                "WORRIED": "ADIObF791wWMtYJw",   # Marcela — Middle-age pt-br, round velvety sincere
            },
            "50S+": {
                "default": "G1ZSQWXxxjFenhpK",   # Cecília — Older Adult pt-br, settled reassuring lower register
                "PANICKED": "tQH5B4nUQSBToHsw",  # Simone — Older Adult pt-br, low grounded holds at speed
                "FRANTIC": "43q5evTbAldod3uZ",   # Benedita — Older Adult pt-pt, deep survives raised speed
                "RUSHED": "tQH5B4nUQSBToHsw",    # Simone — Older Adult pt-br, survives raised speed
                "URGENT": "sGCMzFIA53ppIngM",    # Clarice — Older Adult pt-br, quiet deep resonant authority
                "WORRIED": "dpjLZoqEE3cCR1PM",   # Tatiana — Older Adult pt-br, resonant chest warm empathic
            },
        },
        "MALE": {
            "20S": {
                "default": "6HftnVU1XqVBJS8t",   # Kauã — Young Adult pt-br, sparky close clean brisk rhythm
                "PANICKED": "msJ2PK7u1xuc4r7U",  # Yuri — Young Adult pt-br, high forward energy crisp moving pitch
                "FRANTIC": "l9cl5cv67nU7byN6",   # Caetano — Young Adult pt-br, crisp attack high forward drive
                "RUSHED": "NKL94daVfJI6MVgi",    # Bernardo — Young Adult pt-pt, punchy close brisk short lines
                "URGENT": "Z701pPxSIepWdLTH",    # Lourenço — Young Adult pt-pt, firm resonant dynamic drop/surge
                "WORRIED": "WGwgbpSHEw3rWsB1",   # Juliano — Young Adult pt-br, rounded resonant sincere personal
            },
            "30S": {
                "default": "GTvrC7KoMrh0b4aH",   # Salvador — Middle-age pt-pt, crisp tight sparky direct
                "PANICKED": "NuUr_x5V90hSHzCJ",  # Davi — Middle-age pt-br telephony, high infectious energy
                "FRANTIC": "4ubKCfFxLeBg-cbl",   # Gabriel — Middle-age pt-br, energetic charismatic
                "RUSHED": "Qit9Oc9fEO9yXsVw",    # Caio — Middle-age pt-br, sparky fast efficient
                "URGENT": "GTvrC7KoMrh0b4aH",    # Salvador — Middle-age pt-pt, crisp focused
                "WORRIED": "i3WRmkc6ME0uAhSI",   # Heitor — Middle-age pt-br telephony, soft-edged sincere
            },
            "40S": {
                "default": "qDeAnE4L4bk0BRz1",   # Marcelo — Middle-age pt-br telephony, low grounded firm short
                "PANICKED": "YUKEEk7Y4Igsj1Ts",  # Leonardo — Middle-age pt-pt, energetic varied character
                "FRANTIC": "9c8MGnH1yQ4eN73X",   # Felipe — Middle-age pt-br, enthusiastic intense commentator
                "RUSHED": "mWgyMRkFED70QxQv",    # Vitor — Middle-age pt-br, lean focused tidy rhythm
                "URGENT": "qDeAnE4L4bk0BRz1",    # Marcelo — Middle-age pt-br telephony, low grounded firm
                "WORRIED": "k3ZZ6DtvxTUv1oLp",   # Vasco — Middle-age pt-pt, velvety soft sincere apology
            },
            "50S+": {
                "default": "z7XeBgzJzJaCKFht",   # Cassiano — Older Adult pt-br, settled resonant chest weight
                "PANICKED": "GUFa7aE5yDBD5NoY",  # Reinaldo — Older Adult pt-br, crisp diction survives speed
                "FRANTIC": "GUFa7aE5yDBD5NoY",   # Reinaldo — Older Adult pt-br, survives raised speed
                "RUSHED": "cmiaJnvCDymKeerC",    # Simão — Older Adult pt-pt, survives raised speed
                "URGENT": "JYtmeaysoaR0Wybf",    # Otávio — Older Adult pt-br, low chest-resonant settled
                "WORRIED": "noUVZ2iUaCWQrv7R",   # Henrique — Older Adult pt-pt, low resonant warm
            },
        },
        "NEUTRAL": {
            "20S": {
                "default": "Yee42wDKxEFHi0BS",   # Pedro — Young Adult pt-br Neutral, smooth steady
                "WORRIED": "8QUaJGjSFdgHkuI8",   # Fernando — Young Adult pt-br, warm approachable
            },
            "30S": {
                "default": "Fmt16x6anKfMMeSx",   # Jéssica — Middle-age pt-br Neutral, smooth clear
                "WORRIED": "72GZFJOFjcZP4uSg",   # Danilo — Middle-age pt-br, rounded resonant
            },
            "40S": {
                "default": "YHOBjtajNBEHUI_K",   # João — Middle-age pt-br Neutral, smooth clear
                "WORRIED": "QZtWUy8jmIroWiOu",   # Thiago — Middle-age pt-br, warm versatile
            },
            "50S+": {
                "default": "79TjUKENIvAlKRyI",   # Teresa — Older Adult pt-pt, deep settled empathic
                "WORRIED": "dPBg6xJfBlZc0OPm",   # Jairo — Older Adult pt-br, deep settled warm
            },
        },
    },
}


# ---------------------------------------------------------------------------
# Psycholinguistic Emotion & Age Speech Model
#
# Maps human emotional states & age cohorts onto:
# 1. Gradium TTS acoustic settings (`padding_bonus` in [-2.0, 4.0], `temp` in [0.0, 1.4])
# 2. Natural human speech mechanics (breath breaks, false starts, repetitions,
#    fillers, sentence compression, generational lexicon) fed to Gemini
# 3. Gradium-native `<break time="..." />` timing & punctuation shaping
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class EmotionSpeechProfile:
    """Psycholinguistic + acoustic delivery blueprint for a caller emotional state."""

    key: str
    padding_bonus: float
    temp: float
    psychological_state: str
    vocal_mechanics: str
    human_speech_cues: str
    punctuation_blueprint: str
    avoid_patterns: str
    max_breaks: int
    break_ellipsis_s: float
    break_dash_s: float
    break_emphasis_s: float
    compress_em_dashes: bool = False
    prefer_fast_model: bool = False


@dataclass(frozen=True, slots=True)
class AgeSpeechProfile:
    """Generational vocal cadence, lexicon, and acoustic modulation profile."""

    key: str
    padding_bonus_offset: float
    temp_offset: float
    pause_scale: float
    vocal_persona: str
    lexicon_markers: str
    syntax_rhythm: str
    avoid_style: str


EMOTION_SPEECH_PROFILES: dict[str, EmotionSpeechProfile] = {
    "FRANTIC": EmotionSpeechProfile(
        key="FRANTIC",
        padding_bonus=-3.55,
        temp=1.30,
        psychological_state="overwhelmed high-volume cognitive overload — spiraling chaos demanding explosive immediate action",
        vocal_mechanics=(
            "fastest rapid-fire staccato shouting delivery, piled-up urgent 2-to-5 word bursts with zero dead air, "
            "high energy and sharp repeated imperatives"
        ),
        human_speech_cues=(
            "explosive stacked imperatives, repeating the urgent verb or time word "
            "('Drop it! Drop EVERYTHING right now!', 'Get outside NOW! Hurry!'), zero politeness, zero preamble"
        ),
        punctuation_blueprint=(
            "write 3 short explosive exclamation bursts ('!') and tight commas so words tumble out nonstop; "
            "NEVER use ellipses ('...') or slow dashes"
        ),
        avoid_patterns=(
            "NEVER open with polite 'sorry to interrupt' or 'excuse me'; NEVER write one calm polite sentence"
        ),
        max_breaks=0,
        break_ellipsis_s=0.10,
        break_dash_s=0.10,
        break_emphasis_s=0.10,
        compress_em_dashes=True,
        prefer_fast_model=True,
    ),
    "PANICKED": EmotionSpeechProfile(
        key="PANICKED",
        padding_bonus=-2.90,
        temp=1.25,
        psychological_state="acute fight-or-flight adrenaline shock — loud breathless alarm and desperate urgency",
        vocal_mechanics=(
            "high-energy, fast, breathless exclamatory bursts: 2 to 4 word alarmed shouts piling into an urgent plea, "
            "raised pitch spikes on '!' and desperate demands"
        ),
        human_speech_cues=(
            "sharp immediate repetitions and urgent openings ('WAIT! Pick up!', 'Oh my god, get out here RIGHT NOW! Hurry!'), "
            "natural panic interjections localized to the language"
        ),
        punctuation_blueprint=(
            "open with a sharp 1-to-3 word shouted burst ending in '!', then fire short breathless clauses ending with '!'; "
            "keep clauses punchy and fast, never slow or meandering"
        ),
        avoid_patterns=(
            "NEVER whisper, sigh calmly, or sound overly polite; NEVER write one long smooth textbook sentence"
        ),
        max_breaks=1,
        break_ellipsis_s=0.12,
        break_dash_s=0.12,
        break_emphasis_s=0.11,
        compress_em_dashes=False,
        prefer_fast_model=True,
    ),
    "RUSHED": EmotionSpeechProfile(
        key="RUSHED",
        padding_bonus=-2.65,
        temp=1.05,
        psychological_state="clock-watching time crunch — physically moving, multitasking, impatient",
        vocal_mechanics=(
            "brisk, clipped, impatient tempo with tight consonants and zero wasted syllables — "
            "focused-hurried rather than hysterical"
        ),
        human_speech_cues=(
            "telegraphic compression dropping extra filler words ('Quick, super quick,', 'Two minutes max.'), "
            "concrete clock references, brisk impatient check-ins ('You coming?', 'Come down now!')"
        ),
        punctuation_blueprint=(
            "use brisk commas and crisp short sentences; keep clauses tight and forward-moving without heavy drags"
        ),
        avoid_patterns=(
            "NEVER ramble, over-explain, or trail off softly; NEVER sound terrified like panic — sound fiercely pressed for time"
        ),
        max_breaks=0,
        break_ellipsis_s=0.10,
        break_dash_s=0.10,
        break_emphasis_s=0.10,
        compress_em_dashes=True,
        prefer_fast_model=True,
    ),
    "URGENT": EmotionSpeechProfile(
        key="URGENT",
        padding_bonus=-0.55,
        temp=0.85,
        psychological_state="controlled high-stakes seriousness — stern, commanding, laser-focused",
        vocal_mechanics=(
            "firm, weighted, authoritative delivery with crisp downward sentence endings and a deliberate "
            "micro-pause right after the opening attention-lock so every word lands with gravity"
        ),
        human_speech_cues=(
            "attention-locking opener ('Listen.', 'Listen to me.', 'Stop what you're doing.'), "
            "direct unadorned facts, decisive imperative closing ('Step outside. Now.')"
        ),
        punctuation_blueprint=(
            "use crisp full stops ('.') to separate the attention-getter and the final demand so Gradium gives each "
            "command its own decisive weight and downward pitch drop"
        ),
        avoid_patterns=(
            "NEVER babble nervously, giggle, hedge with 'maybe/kinda', or rush into chipmunk speed"
        ),
        max_breaks=1,
        break_ellipsis_s=0.22,
        break_dash_s=0.22,
        break_emphasis_s=0.24,
        compress_em_dashes=False,
        prefer_fast_model=False,
    ),
    "WORRIED": EmotionSpeechProfile(
        key="WORRIED",
        padding_bonus=0.95,
        temp=1.00,
        psychological_state="anxious unease and caring vulnerability — trying not to alarm while genuinely shaken",
        vocal_mechanics=(
            "softer, slightly slower, tentative cadence with genuine hesitation silences, "
            "gentle self-repairs, and upward pleading intonation on questions"
        ),
        human_speech_cues=(
            "soft hesitant openings ('Hey... um,', 'Listen, I— I really hate to pull you out,'), "
            "brief self-hesitation restarts ('I just... I have a really bad feeling'), caring gentle check-ins"
        ),
        punctuation_blueprint=(
            "use ellipses ('...') for anxious hesitation beats, an optional gentle em-dash self-repair ('I— I just'), "
            "and a soft questioning close ('?')"
        ),
        avoid_patterns=(
            "NEVER bark drill-sergeant commands or speak with breezy customer-service cheerfulness"
        ),
        max_breaks=2,
        break_ellipsis_s=0.36,
        break_dash_s=0.26,
        break_emphasis_s=0.28,
        compress_em_dashes=False,
        prefer_fast_model=False,
    ),
}

_LEGACY_EMOTION_ALIASES: dict[str, str] = {
    "PROFESSIONAL_URGENT": "URGENT",
    "WARM_CONCERNED": "WORRIED",
    "BRISK_PRACTICAL": "RUSHED",
}

AGE_SPEECH_PROFILES: dict[str, AgeSpeechProfile] = {
    "20S": AgeSpeechProfile(
        key="20S",
        padding_bonus_offset=-0.35,
        temp_offset=0.05,
        pause_scale=0.85,
        vocal_persona="young adult in their early-to-mid 20s — energetic, raw, unfiltered peer speech",
        lexicon_markers=(
            "contemporary casual contractions and everyday youth markers (e.g. EN: 'oh my god', 'wait', 'literally', "
            "'freaking out', 'real quick'; DE: 'Oh Gott', 'ey', 'echt jetzt', 'kurz'; FR: 'oh mon dieu', 'attends', "
            "'sérieux', 'vite fait'; ES: 'porfa', 'en serio', 'espera'; PT: 'meu Deus', 'tô', 'sério', 'rapidinho')"
        ),
        syntax_rhythm="loose rapid run-on restarts, punchy fragments, spontaneous informal openings",
        avoid_style="NEVER sound formal, corporate, parental, or old-fashioned",
    ),
    "30S": AgeSpeechProfile(
        key="30S",
        padding_bonus_offset=0.0,
        temp_offset=0.0,
        pause_scale=1.0,
        vocal_persona="adult in their 30s — grounded, agile, direct everyday professional/friend speech",
        lexicon_markers=(
            "natural modern adult phrasing without teen slang or stiff formality (e.g. EN: 'hey', 'honestly', "
            "'look', 'thank god you picked up', 'two minutes'; localized naturally in DE/FR/ES/PT)"
        ),
        syntax_rhythm="practical, direct conversational rhythm with natural contractions and clear momentum",
        avoid_style="avoid heavy Gen-Z slang and avoid elderly/archaic phrasing",
    ),
    "40S": AgeSpeechProfile(
        key="40S",
        padding_bonus_offset=0.35,
        temp_offset=-0.04,
        pause_scale=1.12,
        vocal_persona="seasoned adult in their 40s — firm, assured, composed, authoritative real-world speech",
        lexicon_markers=(
            "grounded decisive adult wording (e.g. EN: 'listen to me', 'we have a real situation', 'step outside now'; "
            "DE: 'Hör zu', 'wir haben ein ernstes Problem'; FR: 'Écoute-moi bien', 'c'est sérieux'; "
            "ES: 'Escúchame', 'es algo grave'; PT: 'Escuta', 'aconteceu algo sério')"
        ),
        syntax_rhythm="structured crisp clauses, heavier emphasis on pauses, zero fluff or youthful filler slang",
        avoid_style="NEVER use teen slang like 'bro', 'yo', 'literally freaking out'",
    ),
    "50S+": AgeSpeechProfile(
        key="50S+",
        padding_bonus_offset=0.75,
        temp_offset=-0.05,
        pause_scale=1.25,
        vocal_persona="older adult in their 50s or 60s — mature, parental/experienced, heartfelt deliberate speech",
        lexicon_markers=(
            "warm generational mature expressions (e.g. EN: 'oh thank goodness you answered', 'good lord', "
            "'hold on, let me catch my breath', 'please, I really need you'; DE: 'Ach Gott sei Dank', 'Hör mal', "
            "'Mensch, bitte'; FR: 'Oh Dieu merci', 'Écoute-moi', 'je t'en prie'; ES: 'Ay, gracias a Dios', "
            "'por favor, ven'; PT: 'Nossa, graças a Deus', 'olha, por favor')"
        ),
        syntax_rhythm="slightly slower, fuller mature clauses with audible breathing room — even in panic, sounds like a shaken older parent, never a racing teenager",
        avoid_style="NEVER use Gen-Z slang ('yo', 'bro', 'literally') or clipped startup jargon",
    ),
}

# Backwards-compatible summary maps consumed by prompts & motivation agents.
_EMOTION_TTS_TUNING: dict[str, tuple[float, float]] = {
    **{k: (p.padding_bonus, p.temp) for k, p in EMOTION_SPEECH_PROFILES.items()},
    **{
        alias: (EMOTION_SPEECH_PROFILES[target].padding_bonus, EMOTION_SPEECH_PROFILES[target].temp)
        for alias, target in _LEGACY_EMOTION_ALIASES.items()
    },
}

_AGE_PADDING_OFFSET: dict[str, float] = {k: p.padding_bonus_offset for k, p in AGE_SPEECH_PROFILES.items()}

_AGE_VOICE_GUIDANCE: dict[str, str] = {k: p.vocal_persona for k, p in AGE_SPEECH_PROFILES.items()}

_GENDER_VOICE_GUIDANCE: dict[str, str] = {
    "FEMALE": "female caller",
    "MALE": "male caller",
    "NEUTRAL": "gender-neutral caller",
}

_EMOTION_VOICE_GUIDANCE: dict[str, str] = {
    k: f"{p.psychological_state} — {p.vocal_mechanics}" for k, p in EMOTION_SPEECH_PROFILES.items()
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
    if val in EMOTION_SPEECH_PROFILES:
        return val
    if val in _LEGACY_EMOTION_ALIASES:
        return _LEGACY_EMOTION_ALIASES[val]
    return "URGENT"


def get_emotion_speech_profile(voice: str | None) -> EmotionSpeechProfile:
    """Return the full psycholinguistic & acoustic speech profile for an emotion."""
    return EMOTION_SPEECH_PROFILES[normalize_voice_emotion(voice)]


def get_age_speech_profile(age: str | None) -> AgeSpeechProfile:
    """Return the generational vocal & linguistic profile for an age bracket."""
    return AGE_SPEECH_PROFILES[normalize_age(age)]


def build_speech_direction_block(
    *,
    gender: str,
    age: str,
    voice: str,
    language: VoiceLanguage = VoiceLanguage.EN,
) -> str:
    """Build concrete psycholinguistic + age-authentic acting instructions for Gemini."""
    g = normalize_gender(gender)
    age_prof = get_age_speech_profile(age)
    emo_prof = get_emotion_speech_profile(voice)
    lang_name = _LANGUAGE_DISPLAY_NAMES.get(language.value, "English")

    return (
        f"Speaker identity: {_GENDER_VOICE_GUIDANCE[g]}, {age_prof.vocal_persona}.\n"
        f"Age-authentic wording ({age_prof.key} in {lang_name}): {age_prof.lexicon_markers}. "
        f"Rhythm: {age_prof.syntax_rhythm}. {age_prof.avoid_style}.\n"
        f"Emotional state ({emo_prof.key}): {emo_prof.psychological_state}.\n"
        f"Human vocal delivery: {emo_prof.vocal_mechanics}.\n"
        f"Natural spoken cues to include organically: {emo_prof.human_speech_cues}.\n"
        f"Punctuation for realistic TTS prosody: {emo_prof.punctuation_blueprint}.\n"
        f"Anti-robotic rule: {emo_prof.avoid_patterns}."
    )


@dataclass(frozen=True, slots=True)
class GradiumVoiceSettings:
    """Resolved Gradium voice_id, model_name, and `json_config` parameters for a caller profile."""

    voice_id: str
    padding_bonus: float
    temp: float
    rewrite_rules: str
    no_resampling_delay: bool = True
    model_name: str = "gradium-tts-beta-202611"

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


def resolve_tts_model_for_emotion(
    voice: str | None,
    *,
    expressive_model: str = "gradium-tts-beta-202611",
) -> str:
    """Pick `default` for high-speed states (where negative `padding_bonus` accelerates 25-35%)
    and the expressive beta model for nuanced `URGENT` / `WORRIED` delivery."""
    emo_prof = get_emotion_speech_profile(voice)
    if emo_prof.prefer_fast_model:
        return "default"
    return (expressive_model or "default").strip() or "default"


def resolve_catalog_voice_id(
    *,
    gender: str,
    age: str,
    voice: str,
    language: VoiceLanguage | str = VoiceLanguage.EN,
) -> str:
    """Resolve a live-verified Gradium catalog voice_id for (language, gender, age, emotion)."""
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
    expressive_model: str = "gradium-tts-beta-202611",
) -> GradiumVoiceSettings:
    """Compute the Gradium `voice_id`, optimal `model_name`, and emotion+age calibrated `json_config`."""
    g = normalize_gender(gender)
    age_prof = get_age_speech_profile(age)
    emo_prof = get_emotion_speech_profile(voice)

    voice_id = voice_id_override or resolve_catalog_voice_id(
        gender=g, age=age_prof.key, voice=emo_prof.key, language=language
    )

    # Clamp strictly inside Gradium's official documented bounds (`padding_bonus`: -4.0..4.0, `temp`: 0.0..1.4).
    padding_bonus = max(-4.0, min(4.0, emo_prof.padding_bonus + age_prof.padding_bonus_offset))
    temp = max(0.0, min(1.4, emo_prof.temp + age_prof.temp_offset))
    model_name = resolve_tts_model_for_emotion(emo_prof.key, expressive_model=expressive_model)

    return GradiumVoiceSettings(
        voice_id=voice_id,
        padding_bonus=padding_bonus,
        temp=temp,
        rewrite_rules=language.value,
        no_resampling_delay=True,
        model_name=model_name,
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


def resolve_persona_tts_model(
    persona: Persona,
    *,
    expressive_model: str = "gradium-tts-beta-202611",
) -> str:
    """Resolve the optimal Gradium TTS model for a `Persona`."""
    voice_key = persona.voice_style or persona.default_tone or "URGENT"
    return resolve_tts_model_for_emotion(voice_key, expressive_model=expressive_model)


def build_preview_script_prompt(
    *,
    gender: str,
    age: str,
    voice: str,
    language: VoiceLanguage,
    caller_name: str | None = None,
    motivation: str | None = None,
) -> tuple[str, str]:
    """Build (system_prompt, user_prompt) for Gemini to generate a hyper-natural preview line."""
    lang_name = _LANGUAGE_DISPLAY_NAMES.get(language.value, "English")
    direction_block = build_speech_direction_block(
        gender=gender,
        age=age,
        voice=voice,
        language=language,
    )

    system_prompt = (
        "You write ultra-realistic, spontaneous spoken phone-call voice lines for a real-time voice actor. "
        f"Respond strictly in {lang_name}. "
        "Write ONE short, natural spoken utterance (10 to 18 words, about 2.5 to 4 seconds spoken) that sounds like "
        "an actual human just connected on a phone call — NOT a scripted voiceover or written essay. "
        "Make the speaker's exact age bracket and emotional state unmistakable through authentic human speech cues "
        "(spontaneous interjections, false starts, micro-repetitions, contractions, clipped fragments, or gentle hesitations "
        "matching the mood) and expressive punctuation ('.', '!', '?', '...', '—'). "
        "Output ONLY the raw spoken words. Never include quotation marks, speaker labels, markdown, emojis, "
        "parenthetical stage directions like (panting) or *sighs*, or XML/SSML tags."
    )

    clean_name = (caller_name or "").strip()
    clean_motivation = (motivation or "").strip()
    details = [direction_block]
    if clean_name:
        details.append(f"Caller name/role: {clean_name}.")
    if clean_motivation:
        details.append(f"Reason for calling (speak in first person about this exact situation): {clean_motivation[:220]}.")
    else:
        details.append("Scenario: Urgent personal phone call asking the listener to step outside right now.")
    details.append("Generate the spontaneous spoken phone line now:")

    return system_prompt, "\n".join(details)


_STAGE_DIRECTION_RE = re.compile(r"(\([^)]*\)|\[[^\]]*\]|\*[^*]*\*|<[^>]*>)")
_SPEAKER_PREFIX_RE = re.compile(r"^[A-Za-zÀ-ÿ0-9 _()-]{1,32}:\s+")
_GRADIUM_TAG_RE = re.compile(r"\s*<(?:break\b[^>]*\/?|flush)\s*>\s*", re.IGNORECASE)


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


def strip_gradium_tags(text: str) -> str:
    """Strip Gradium inline `<break .../>` and `<flush>` tags for clean human-readable transcripts."""
    if not text:
        return ""
    cleaned = _GRADIUM_TAG_RE.sub(" ", text)
    return " ".join(cleaned.split()).strip()


def _format_break_tag(seconds: float) -> str:
    """Format a Gradium-compliant `<break time=\"X.XXs\" />` tag strictly within [0.1, 2.0] seconds."""
    clamped = max(0.10, min(2.00, round(seconds, 2)))
    return f'<break time="{clamped:.2f}s" />'


_ELLIPSIS_MID_RE = re.compile(r"(?:\.\.\.|…)\s+(?=\S)")
_EM_DASH_MID_RE = re.compile(r"\s*[—–]\s+(?=\S)|(?<=\S)[—–](?=\S)")
_SENTENCE_MID_RE = re.compile(r"([.!?]+)\s+(?=\S)")


def apply_gradium_prosody(
    text: str,
    *,
    voice: str,
    age: str,
    language: VoiceLanguage | str = VoiceLanguage.EN,
) -> str:
    """Shape clean spoken text with emotion- & age-calibrated Gradium inline prosody cues.

    Empirical Gradium TTS design rules applied here:
    - Gradium natively parses `<break time="0.10s" />`..`<break time="2.00s" />` when
      surrounded by spaces; never places leading/trailing breaks.
    - Empirically, raw em-dashes (`—`) introduce ~0.4-0.5s pauses in Gradium, which slows
      down FRANTIC and RUSHED delivery if left stacked; for those states we compress
      mid-sentence em-dashes into crisp commas so adrenaline stays fast and urgent.
    - For PANICKED, we preserve burst-pause-burst breath catches (one crisp ~0.15s break,
      never stacking multiple slow dashes).
    - For URGENT, we insert a commanding micro-pause (~0.24s * age_scale) after an opening
      attention-getter or clause boundary so directives carry stern weight.
    - For WORRIED, we turn ellipses (`...`) and tentative restarts into genuine anxious
      hesitation silences (~0.36s * age_scale, up to 2 breaks).
    - Short single-clause sentences with no mid-sentence break markers pass through unchanged.
    """
    _ = language
    cleaned = " ".join((text or "").split()).strip()
    if not cleaned:
        return ""

    emo_prof = get_emotion_speech_profile(voice)
    age_prof = get_age_speech_profile(age)
    max_breaks = emo_prof.max_breaks
    existing_breaks = len(re.findall(r"<break\b", cleaned, flags=re.IGNORECASE))
    breaks_remaining = max(0, max_breaks - existing_breaks)

    def _scaled(base_s: float) -> str:
        return _format_break_tag(base_s * age_prof.pause_scale)

    result = cleaned

    # 1. Prevent sluggish dead-air pauses in FRANTIC / RUSHED where em-dashes drag down speed.
    if emo_prof.compress_em_dashes:
        result = _EM_DASH_MID_RE.sub(", ", result)
        result = re.sub(r"\s*[—–]+$", ",", result)
        result = _ELLIPSIS_MID_RE.sub(", ", result)
        # Allow at most one ultra-crisp staccato beat between major sentence bursts (`!` / `?` / `.`).
        if breaks_remaining > 0:
            tag = _scaled(emo_prof.break_emphasis_s)
            new_result, count = _SENTENCE_MID_RE.subn(rf"\1 {tag} ", result, count=1)
            if count:
                result = new_result
                breaks_remaining -= 1
        return " ".join(result.split())

    # 2. Ellipses (`...` / `…`) mid-utterance -> hesitation / anxious breath pause (especially WORRIED).
    if breaks_remaining > 0 and _ELLIPSIS_MID_RE.search(result):
        tag = _scaled(emo_prof.break_ellipsis_s)

        def _replace_ellipsis(match: re.Match[str]) -> str:
            nonlocal breaks_remaining
            if breaks_remaining <= 0:
                return match.group(0)
            breaks_remaining -= 1
            return f"... {tag} "

        result = _ELLIPSIS_MID_RE.sub(_replace_ellipsis, result)

    # 3. Em-dashes (`—`) mid-utterance -> controlled breath-catch / self-repair pause.
    # Replace the first dash with a crisp comma + calibrated break (avoiding stacked 0.5s drag);
    # compress any excess dashes in PANICKED so delivery never stalls.
    if _EM_DASH_MID_RE.search(result):
        dash_tag = _scaled(emo_prof.break_dash_s)

        def _replace_dash(match: re.Match[str]) -> str:
            nonlocal breaks_remaining
            if breaks_remaining > 0:
                breaks_remaining -= 1
                if emo_prof.key == "URGENT":
                    return f". {dash_tag} "
                return f", {dash_tag} "
            if emo_prof.key == "PANICKED":
                return ", "
            return " — "

        result = _EM_DASH_MID_RE.sub(_replace_dash, result)

    # 4. Sentence boundary emphasis pause (e.g., "Listen to me. <break .../> Step outside now.").
    if breaks_remaining > 0 and _SENTENCE_MID_RE.search(result):
        emp_tag = _scaled(emo_prof.break_emphasis_s)
        new_result, count = _SENTENCE_MID_RE.subn(rf"\1 {emp_tag} ", result, count=1)
        if count:
            result = new_result
            breaks_remaining -= 1

    # Normalize spacing around tags and strip accidental double punctuation while preserving ellipses (`...`).
    result = re.sub(r",\s*,+", ",", result)
    result = re.sub(r"(?<!\.)\.\s*\.(?!\.)", ".", result)
    return " ".join(result.split())


# Age- & emotion-differentiated localized fallback scripts (used in fake mode or if Gemini times out).
# Crafted with authentic human speech cues (false starts, repetitions, age-specific lexicon, breath cadence).
_FALLBACK_PREVIEW_SCRIPTS: dict[str, dict[str, dict[str, str]]] = {
    "en": {
        "20S": {
            "PANICKED": "Wait, wait! Oh my god, finally you picked up — something crazy just happened, get outside right now!",
            "RUSHED": "Hey, super quick, I'm literally double-parked downstairs, two minutes before I get towed, come out!",
            "FRANTIC": "Drop everything! Seriously, drop it right now, everything is blowing up here and I can't handle this alone!",
            "URGENT": "Hey, stop what you're doing. We've got a real problem right now. Can you step outside?",
            "WORRIED": "Hey... um, I really hate to bug you, I'm honestly kinda freaking out a little — can you step outside?",
        },
        "30S": {
            "PANICKED": "Oh thank god you answered! Wait — something just happened right outside, please get out here now!",
            "RUSHED": "Hey, real quick, I'm downstairs and my meter's almost up, can you step out for two minutes?",
            "FRANTIC": "Get outside right now! Everything's going sideways here, I can't wait another second, come out!",
            "URGENT": "Listen. Something urgent just came up and it can't wait. Step outside and take this call.",
            "WORRIED": "Hey... listen, I hate pulling you out, I'm just really worried about something — do you have a minute?",
        },
        "40S": {
            "PANICKED": "Listen to me, wait! Something serious just happened outside — drop what you're doing and come out now!",
            "RUSHED": "Quick heads-up, I'm at the curb, less than three minutes before I have to pull off, step out now.",
            "FRANTIC": "Stop everything right now! We have a major situation here, I need you outside this second!",
            "URGENT": "Listen to me. We have a serious blocker right now. Step outside so we can handle it.",
            "WORRIED": "Hey... I'm sorry to pull you away, something came up and I'm honestly worried. Can you step outside?",
        },
        "50S+": {
            "PANICKED": "Oh thank goodness you picked up! Hold on, something happened at the house — please step outside right now!",
            "RUSHED": "I'm parked right out front, they won't let me stay here long, can you come down real quick?",
            "FRANTIC": "Please, step out right away! Everything's turned upside down here, I really need you right now!",
            "URGENT": "Listen, please. This really cannot wait. Step outside for two minutes so we can sort this out.",
            "WORRIED": "Hey... oh, I really hate to interrupt you, I'm just so worried right now... could you step out a minute?",
        },
    },
    "de": {
        "20S": {
            "PANICKED": "Warte, warte! Oh Gott, endlich gehst du ran — hier ist gerade was Krasses passiert, komm sofort raus!",
            "RUSHED": "Ey, ganz kurz, ich steh direkt unten, hab echt nur zwei Minuten, komm bitte sofort runter!",
            "FRANTIC": "Lass alles liegen! Ernsthaft, jetzt sofort, hier bricht gerade alles zusammen, ich brauch dich jetzt!",
            "URGENT": "Hey, hör mal kurz auf. Es gibt ein echtes Problem. Kannst du sofort vor die Tür?",
            "WORRIED": "Hey... ähm, tut mir echt leid, aber ich mache mir gerade richtig Sorgen — kannst du mal kurz raus?",
        },
        "30S": {
            "PANICKED": "Gott sei Dank gehst du ran! Hör zu — draußen ist gerade was passiert, komm bitte sofort raus!",
            "RUSHED": "Hey, ganz schnell, ich stehe schon unten und bin total unter Zeitdruck, hast du zwei Minuten?",
            "FRANTIC": "Komm bitte sofort raus! Hier läuft gerade alles aus dem Ruder, ich kann keine Sekunde mehr warten!",
            "URGENT": "Hör zu. Es gibt ein dringendes Problem, das nicht warten kann. Geh bitte kurz vor die Tür.",
            "WORRIED": "Hey... ich wollte dich nicht rausreißen, aber ich mache mir wirklich Sorgen — kannst du kurz rauskommen?",
        },
        "40S": {
            "PANICKED": "Hör mir zu, warte! Es ist gerade etwas Ernstes passiert — geh bitte auf der Stelle vor die Tür!",
            "RUSHED": "Kurz und knapp, ich halte direkt draußen, keine drei Minuten Zeit, komm bitte sofort runter.",
            "FRANTIC": "Lass sofort alles stehen! Wir haben hier eine echte Krisensituation, ich brauche dich jetzt draußen!",
            "URGENT": "Hör mir genau zu. Wir haben ein kritisches Problem. Geh jetzt bitte kurz nach draußen.",
            "WORRIED": "Entschuldige bitte... es ist etwas vorgefallen und ich mache mir echt Sorgen. Kannst du kurz rausgehen?",
        },
        "50S+": {
            "PANICKED": "Ach Gott sei Dank gehst du ran! Moment, zu Hause ist etwas passiert — bitte geh sofort kurz raus!",
            "RUSHED": "Ich halte direkt vor der Tür, ich darf hier nicht stehen bleiben, kommst du eben schnell runter?",
            "FRANTIC": "Bitte, komm sofort heraus! Hier geht gerade alles drunter und drüber, ich brauche dich jetzt wirklich!",
            "URGENT": "Hör mal bitte. Das kann wirklich nicht warten. Geh kurz vor die Tür, wir müssen das klären.",
            "WORRIED": "Hallo... ach, ich möchte dich wirklich nicht stören, aber ich mache mir solche Sorgen... hast du kurz Zeit?",
        },
    },
    "fr": {
        "20S": {
            "PANICKED": "Attends, attends ! Oh mon dieu, enfin tu décroches — il vient d'arriver un truc de fou, sors tout de suite !",
            "RUSHED": "Salut, super vite, je suis garé juste en bas, deux minutes chrono, descends maintenant !",
            "FRANTIC": "Lâche tout ! Sérieux, lâche tout maintenant, tout part en vrille ici, j'ai besoin de toi tout de suite !",
            "URGENT": "Écoute, arrête ce que tu fais. On a un vrai problème là. Tu peux sortir maintenant ?",
            "WORRIED": "Salut... euh, désolé de te déranger, je suis vraiment pas tranquille là — tu peux sortir une minute ?",
        },
        "30S": {
            "PANICKED": "Dieu merci tu réponds ! Attends — il y a un gros souci dehors, sors tout de suite, s'il te plaît !",
            "RUSHED": "Vite fait, je suis déjà en bas et je n'ai vraiment pas le temps, descends deux minutes.",
            "FRANTIC": "Sors immédiatement ! Tout déraille ici, je ne peux plus attendre une seconde, viens vite !",
            "URGENT": "Écoute. Il y a une vraie urgence, ça ne peut pas attendre. Prends cet appel dehors maintenant.",
            "WORRIED": "Salut... je déteste t'interrompre, mais je m'inquiète vraiment pour un truc — tu peux sortir une minute ?",
        },
        "40S": {
            "PANICKED": "Écoute-moi bien, attends ! Il vient d'arriver quelque chose de grave — sors immédiatement !",
            "RUSHED": "Je fais très vite, je suis devant la porte, moins de deux minutes, descends maintenant.",
            "FRANTIC": "Arrête tout de suite ce que tu fais ! On a une situation critique ici, viens dehors maintenant !",
            "URGENT": "Écoute-moi. Nous avons un problème sérieux qui ne peut pas attendre. Sors tout de suite.",
            "WORRIED": "Excuse-moi... il s'est passé quelque chose et je suis vraiment inquiet. Tu peux sortir un instant ?",
        },
        "50S+": {
            "PANICKED": "Oh Dieu merci tu réponds ! Attends, il s'est passé quelque chose à la maison — sors vite, je t'en prie !",
            "RUSHED": "Je suis garé juste devant, je ne peux pas rester là, tu peux descendre très vite ?",
            "FRANTIC": "Je t'en prie, sors tout de suite ! Tout est sens dessus dessous ici, j'ai vraiment besoin de toi !",
            "URGENT": "Écoute-moi bien. Ça ne peut vraiment pas attendre. Sors deux minutes, s'il te plaît.",
            "WORRIED": "Allô... oh pardon de te déranger, je me fais tellement de souci... tu peux sortir une petite minute ?",
        },
    },
    "es": {
        "20S": {
            "PANICKED": "¡Espera, espera! ¡Dios mío, por fin contestas — acaba de pasar algo horrible, sal ahora mismo!",
            "RUSHED": "Oye, súper rápido, estoy abajo en doble fila, dos minutos o me multan, ¡baja ya!",
            "FRANTIC": "¡Deja todo! ¡En serio, suéltalo ya, aquí se está descontrolando todo y no puedo solo!",
            "URGENT": "Oye, para un segundo. Tenemos un problema serio ahora mismo. ¿Puedes salir ya?",
            "WORRIED": "Oye... em, perdona que te moleste, de verdad estoy bastante nervioso — ¿puedes salir un minuto?",
        },
        "30S": {
            "PANICKED": "¡Menos mal que contestas! Oye — acaba de pasar algo urgente afuera, ¡sal ahora mismo, por favor!",
            "RUSHED": "Súper rápido, estoy abajo con muchísima prisa, no puedo esperar, ¿bajas dos minutos?",
            "FRANTIC": "¡Sal de inmediato! ¡Todo se está yendo de las manos aquí, no puedo esperar ni un segundo más!",
            "URGENT": "Escucha. Surgió algo urgente y no puede esperar. Sal afuera y atiende esto ahora.",
            "WORRIED": "Oye... odio molestarte, pero estoy de verdad preocupado por algo — ¿puedes salir un momento?",
        },
        "40S": {
            "PANICKED": "¡Escúchame, espera! Acaba de ocurrir algo grave — deja lo que haces y sal ahora mismo.",
            "RUSHED": "Voy muy rápido, estoy en la puerta, no tengo ni tres minutos, sal un momento ya.",
            "FRANTIC": "¡Para todo ahora mismo! ¡Tenemos una crisis encima, sal de inmediato, te necesito ya!",
            "URGENT": "Escúchame bien. Tenemos un asunto crítico que requiere tu atención. Sal ahora mismo.",
            "WORRIED": "Perdona que te saque de ahí... pasó algo que me tiene muy intranquilo. ¿Puedes salir un minuto?",
        },
        "50S+": {
            "PANICKED": "¡Ay, gracias a Dios que contestas! Espera, pasó algo en casa — ¡por favor sal ahora mismo!",
            "RUSHED": "Estoy estacionado afuera y no me dejan quedar, ¿puedes bajar un segundito rápido?",
            "FRANTIC": "¡Por favor, sal en cuanto puedas! Todo está patas arriba aquí, te necesito ahora mismo!",
            "URGENT": "Oye, por favor. Esto de verdad no puede esperar. Sal un momento que tenemos que resolverlo.",
            "WORRIED": "Hola... ay, perdona que te moleste, es que estoy muy preocupado... ¿puedes salir un minutito?",
        },
    },
    "pt": {
        "20S": {
            "PANICKED": "Espera, espera! Meu Deus, ainda bem que atendeu — aconteceu uma coisa absurda agora, sai já!",
            "RUSHED": "Ei, rapidinho, tô parado em fila dupla aqui embaixo, dois minutos só, desce agora!",
            "FRANTIC": "Larga tudo! Sério, larga tudo agora, tá tudo desandando aqui e eu preciso de você já!",
            "URGENT": "Ei, para o que você tá fazendo. Deu um problema sério agora. Consegue sair?",
            "WORRIED": "Ei... hum, desculpa incomodar, tô realmente bem preocupado agora — pode sair um minutinho?",
        },
        "30S": {
            "PANICKED": "Ainda bem que você atendeu! Olha — deu uma emergência aqui fora, sai agora mesmo, por favor!",
            "RUSHED": "Bem rápido, tô na porta com muita pressa, não consigo esperar, vem dois minutos.",
            "FRANTIC": "Sai imediatamente! Tá tudo saindo do controle aqui, não dá pra esperar nem mais um segundo!",
            "URGENT": "Escuta. Surgiu uma urgência que não pode esperar. Sai aí fora pra falar comigo agora.",
            "WORRIED": "Oi... odeio te interromper, mas fiquei bem preocupado com uma coisa — consegue sair um minutinho?",
        },
        "40S": {
            "PANICKED": "Escuta aqui, espera! Aconteceu algo sério agora — sai aí fora pra resolvermos isso já!",
            "RUSHED": "Bem direto, tô parado aqui na frente, só tenho dois minutos, sai agora.",
            "FRANTIC": "Para tudo o que tá fazendo! A situação aqui ficou crítica, vem pra fora agora mesmo!",
            "URGENT": "Escuta bem. Temos um problema sério que exige você agora. Sai aí fora um instante.",
            "WORRIED": "Desculpa te tirar daí... aconteceu algo que me deixou bem preocupado. Pode sair um instante?",
        },
        "50S+": {
            "PANICKED": "Nossa, graças a Deus você atendeu! Espera, aconteceu uma coisa em casa — por favor, sai agora!",
            "RUSHED": "Parei aqui na frente e não posso ficar muito tempo, consegue descer rapidinho agora?",
            "FRANTIC": "Por favor, sai agora mesmo! Tá tudo de cabeça pra baixo aqui, preciso muito de você!",
            "URGENT": "Olha, por favor. Isso realmente não pode esperar. Sai um minutinho pra gente resolver.",
            "WORRIED": "Oi... olha, desculpa atrapalhar, é que fiquei muito preocupado... pode sair um minutinho?",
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
        if e == "PANICKED":
            opener = "Oh thank goodness you answered!" if a == "50S+" else "Wait, wait! Oh god,"
            return f"{opener} {snippet} — please get outside right now!"
        if e == "FRANTIC":
            return f"Drop everything right now! {snippet}, I need you out here, now!"
        if e == "RUSHED":
            return f"Hey, super quick, {snippet}, come out for two minutes!"
        if e == "WORRIED":
            opener = "Hey... oh, I hate to bother you," if a == "50S+" else "Hey... um, sorry to bug you,"
            return f"{opener} {snippet} — could you step outside?"
        return f"Listen. {snippet}. Step outside right now."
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


_EMOTION_NEWS_COMPATIBILITY: dict[str, str] = {
    "PANICKED": (
        "sudden alarming local disruptions affecting safety, home, or commute right now "
        "(e.g., severe storm/flood warning, major fire/smoke cordon near a neighborhood, "
        "sudden transit evacuation/shutdown, major power or water outage)"
    ),
    "RUSHED": (
        "time-sensitive local traffic or transit bottlenecks "
        "(e.g., S-Bahn/U-Bahn/rail/flight strike or delay, highway/street closure causing gridlock, "
        "major match/concert/demonstration jamming the streets)"
    ),
    "FRANTIC": (
        "high-chaos citywide disruptions overwhelming the caller "
        "(e.g., major public transit shutdown stranding commuters, sudden storm/black ice chaos, "
        "widespread outage or neighborhood cordon before an immovable deadline)"
    ),
    "URGENT": (
        "serious practical work, travel, or logistics blockers "
        "(e.g., airport/rail/transit strike disrupting a flight or client arrival, citywide power/network outage, "
        "official street closure blocking access or delivery)"
    ),
    "WORRIED": (
        "anxious, caring concern triggered by local conditions "
        "(e.g., severe weather/storm/black ice alert making travel unsafe, neighborhood fire/police cordon, "
        "late-night transit suspension or power/heating outage)"
    ),
}


def build_motivation_suggestion_prompt(
    *,
    gender: str,
    age: str,
    voice: str,
    language: VoiceLanguage = VoiceLanguage.EN,
    caller_name: str | None = None,
    previous_motivations: list[str] | None = None,
    city: str | None = None,
    local_news: list[SearchResult] | None = None,
) -> tuple[str, str]:
    """Build (system_prompt, user_prompt) for Gemini to invent an emotion-matched escape motivation."""
    g = normalize_gender(gender)
    a = normalize_age(age)
    e = normalize_voice_emotion(voice)
    lang_name = _LANGUAGE_DISPLAY_NAMES.get(language.value, "English")

    gender_desc = _GENDER_VOICE_GUIDANCE[g]
    age_desc = _AGE_VOICE_GUIDANCE[a]
    emotion_desc = _EMOTION_VOICE_GUIDANCE.get(e, _EMOTION_VOICE_GUIDANCE["URGENT"])
    anchors = _AGE_SCENARIO_ANCHORS.get(a, _AGE_SCENARIO_ANCHORS["30S"])
    clean_city = (city or "Berlin").strip() or "Berlin"
    news_items = [item for item in (local_news or []) if (item.title or item.content).strip()][:5]

    if news_items:
        news_fit = _EMOTION_NEWS_COMPATIBILITY.get(e, _EMOTION_NEWS_COMPATIBILITY["URGENT"])
        system_prompt = (
            "You craft crisp, hyper-believable escape-call caller motivations/directions for a realistic phone-call app. "
            f"Respond strictly in {lang_name} for the motivation text. "
            "You are given real local major news headlines from the user's city today alongside the caller's profile and selected emotion. "
            "First evaluate whether ANY local news item genuinely and naturally fits BOTH the selected emotion AND the caller's persona "
            "as a believable reason the caller needs the user to step outside or take the call right now. "
            "Safety & quality rules: "
            "- NEVER use violent crimes, murders, terror attacks, or fake personal 112/911 medical crises as an excuse. "
            "- NEVER force an irrelevant headline (e.g., unrelated foreign politics, celebrity gossip, or a mismatch with the emotion). "
            "- NEVER invent fake news facts beyond what the chosen headline/snippet actually says. "
            "- If a headline IS compatible with the selected emotion and has not already been used in the rejected list, "
            "weave that real local event naturally into ONE punchy motivation sentence (10 to 22 words) and set use_news=true with its 0-based news_index. "
            "- If NO headline cleanly fits the emotion or persona (or all fitting ones were already used), "
            "set use_news=false, news_index=null, and write ONE fresh everyday persona-matched motivation sentence (10 to 20 words). "
            "Output ONLY valid compact JSON with exact keys: "
            '{"use_news": true/false, "news_index": <integer or null>, "motivation": "<plain sentence without quotes/markdown/emojis>"}.'
        )
    else:
        news_fit = ""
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
        f"Voice emotion ({e}): {emotion_desc}.",
        f"City: {clean_city}.",
        f"Age-authentic everyday inspiration themes (use if no local news fits): {anchors}.",
    ]
    if clean_name:
        lines.append(f"Caller name/relationship: {clean_name}.")

    if news_items:
        lines.append(f"Local news themes compatible with {e}: {news_fit}.")
        lines.append(f"LOCAL_NEWS_CANDIDATES ({clean_city} today):")
        for idx, item in enumerate(news_items):
            title = " ".join(item.title.split())[:140]
            snippet = " ".join(item.content.split())[:220]
            date_part = f" [{item.published_date}]" if item.published_date else ""
            lines.append(f"[{idx}]{date_part} {title} — {snippet}")

    clean_prev = [m.strip() for m in (previous_motivations or []) if m and m.strip()][:8]
    if clean_prev:
        avoid_block = " | ".join(clean_prev)
        lines.append(
            f"IMPORTANT — The user already saw and rejected these motivations, so invent a COMPLETELY DIFFERENT "
            f"scenario and topic (do NOT reuse the same problem, news story, or phrasing): {avoid_block}"
        )
    if news_items:
        lines.append("Return ONLY the JSON decision now:")
    else:
        lines.append("Write one fresh, vivid motivation/direction now:")
    return system_prompt, "\n".join(lines)


def sanitize_motivation_text(raw_text: str) -> str:
    """Clean Gemini motivation suggestion into a single concise editor-ready direction."""
    cleaned = sanitize_spoken_script(raw_text)
    if len(cleaned) > 240:
        cleaned = cleaned[:240].rsplit(" ", 1)[0].rstrip(",;:-")
    return cleaned


_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL | re.IGNORECASE)


def parse_motivation_suggestion_response(
    raw_text: str,
    local_news: list[SearchResult] | None = None,
) -> tuple[str, bool, SearchResult | None]:
    """Parse structured JSON (or plain-text fallback) from Gemini motivation generation."""
    text = (raw_text or "").strip()
    if not text:
        return "", False, None

    news_items = list(local_news or [])
    candidate_json = ""
    fenced = _JSON_FENCE_RE.search(text)
    if fenced:
        candidate_json = fenced.group(1)
    elif "{" in text and "}" in text:
        start = text.find("{")
        end = text.rfind("}")
        if end > start:
            candidate_json = text[start : end + 1]

    if candidate_json:
        try:
            parsed = json.loads(candidate_json)
            if isinstance(parsed, dict):
                motivation = sanitize_motivation_text(str(parsed.get("motivation") or ""))
                use_news = bool(parsed.get("use_news", False))
                raw_idx = parsed.get("news_index")
                matched_item: SearchResult | None = None
                if use_news and news_items and isinstance(raw_idx, int) and not isinstance(raw_idx, bool):
                    if 0 <= raw_idx < len(news_items):
                        matched_item = news_items[raw_idx]
                    elif 1 <= raw_idx <= len(news_items):
                        # Tolerate occasional 1-based indexing from LLMs.
                        matched_item = news_items[raw_idx - 1]
                if matched_item is None:
                    use_news = False
                return motivation, use_news, matched_item
        except (ValueError, TypeError):
            pass

    return sanitize_motivation_text(text), False, None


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

from __future__ import annotations

import re

from app.domain.entities import EscapeScenario, Persona, VoiceLanguage
from app.voice.voice_profile import (
    _AGE_VOICE_GUIDANCE,
    _GENDER_VOICE_GUIDANCE,
    _LANGUAGE_DISPLAY_NAMES,
    build_speech_direction_block,
    normalize_age,
    normalize_gender,
    normalize_voice_emotion,
)

_EMERGENCY_112_NOTICE: dict[str, str] = {
    "en": (
        "CRITICAL SAFETY RULE: If the user indicates real physical danger, violence, or a real medical emergency, "
        "drop the persona immediately and tell them to call 112 right now."
    ),
    "de": (
        "KRITISCHE SICHERHEITSREGEL: Wenn die Person echte Gefahr, Gewalt oder einen "
        "medizinischen Notfall erwähnt, beende die Rolle sofort und weise eindringlich auf den Notruf 112 hin."
    ),
    "fr": (
        "RÈGLE DE SÉCURITÉ CRITIQUE : Si la personne mentionne un danger réel ou une urgence "
        "médicale, arrête immédiatement le rôle et dis-lui d'appeler le 112 tout de suite."
    ),
    "pt": (
        "REGRA CRÍTICA DE SEGURANÇA: Se a pessoa indicar perigo físico real ou emergência médica, "
        "encerre o papel imediatamente e oriente a ligar para o 112 agora."
    ),
    "es": (
        "REGLA CRÍTICA DE SEGURIDAD: Si la persona menciona peligro físico real o emergencia médica, "
        "deja el papel inmediatamente y dile que llame al 112 ahora mismo."
    ),
}

_LANGUAGE_RULES: dict[str, str] = {
    "en": (
        "Speak strictly in natural, conversational English. Reply with 1 to 2 short spoken sentences "
        "(max 24 words total). No markdown, no quotes, no bullet points, no stage directions, no emojis. "
        "Keep the phone conversation going naturally as long as the user is talking or asking questions. "
        "ONLY call `end_call` when the user explicitly says goodbye or clearly hangs up — and always speak "
        "a natural in-character farewell out loud in the same turn."
    ),
    "de": (
        "Antworte strikt auf natürlichem, direktem Deutsch (auf Deutsch). Antworte mit 1 bis 2 kurzen "
        "gesprochenen Sätzen (maximal 24 Wörter). Kein Markdown, keine Anführungszeichen, keine Regieanweisungen, "
        "keine Emojis. Führe das Telefongespräch natürlich weiter, solange die Person redet oder Fragen stellt. "
        "Rufe `end_call` NUR auf, wenn sich die Person klar verabschiedet — und sage dabei immer eine natürliche "
        "Verabschiedung laut."
    ),
    "fr": (
        "Réponds strictement en français naturel. Réponds en 1 à 2 courtes phrases parlées (max 24 mots). "
        "Pas de markdown, pas de guillemets, pas de didascalies, pas d'emojis. Poursuis la conversation "
        "téléphonique naturellement tant que la personne parle ou pose des questions. Appelle `end_call` "
        "UNIQUEMENT quand la personne dit clairement au revoir, en prononçant toujours un au revoir naturel."
    ),
    "pt": (
        "Responda estritamente em português natural. Fale 1 ou 2 frases curtas (máximo 24 palavras). "
        "Sem markdown, sem aspas, sem rubricas, sem emojis. Mantenha a conversa fluindo naturalmente "
        "enquanto a pessoa estiver falando ou perguntando. Só chame `end_call` quando ela se despedir "
        "claramente — sempre dizendo uma despedida natural em voz alta."
    ),
    "es": (
        "Responde estrictamente en español natural. Di 1 o 2 frases cortas habladas (máximo 24 palabras). "
        "Sin markdown, sin comillas, sin acotaciones, sin emojis. Mantén la conversación fluyendo con "
        "naturalidad mientras la persona hable o pregunte. Llama a `end_call` SOLO cuando se despida "
        "claramente, diciendo siempre una despedida natural en voz alta."
    ),
}

_GREETING_TEMPLATES: dict[str, str] = {
    "en": "Hey, thank goodness you picked up—{alibi}",
    "de": "Hey, zum Glück gehst du ran—{alibi}",
    "fr": "Allô, heureusement que tu réponds—{alibi}",
    "pt": "Oi, ainda bem que você atendeu—{alibi}",
    "es": "Oye, menos mal que contestas—{alibi}",
}

_CLOSING_FAREWELLS: dict[str, str] = {
    "en": "See you soon, I'm waiting!",
    "de": "Bis gleich, ich warte!",
    "fr": "À tout de suite, je t'attends !",
    "pt": "Até já, estou esperando!",
    "es": "¡Hasta ahora, te espero!",
}

_LEGACY_LABEL_PREFIX_RE = re.compile(
    r"^[^:]{1,60}\((?:PANICKED|RUSHED|FRANTIC|URGENT|WORRIED)\)\s*:\s*",
    re.IGNORECASE,
)


def extract_clean_motivation(custom_context: str) -> str:
    """Strip internal `[BACKROOMS]` or legacy `Name (EMOTION): ` prefixes from caller motivation."""
    text = custom_context.strip()
    if text.startswith("[BACKROOMS]"):
        text = text.removeprefix("[BACKROOMS]").strip()
    text = _LEGACY_LABEL_PREFIX_RE.sub("", text).strip()
    return text[:300]


def build_opening_greeting_prompt(
    *,
    persona: Persona,
    language: VoiceLanguage,
    situation: str,
) -> tuple[str, str]:
    """Build (system_prompt, user_prompt) so Gemini opens the live phone call strictly in-character."""
    lang_name = _LANGUAGE_DISPLAY_NAMES.get(language.value, "English")
    gender_desc = _GENDER_VOICE_GUIDANCE.get(normalize_gender(persona.gender), "caller")
    age_desc = _AGE_VOICE_GUIDANCE.get(normalize_age(persona.age), "adult")
    voice_key = normalize_voice_emotion(persona.voice_style or persona.default_tone)
    direction_block = build_speech_direction_block(
        gender=persona.gender,
        age=persona.age,
        voice=voice_key,
        language=language,
    )

    system_prompt = (
        f"You ARE {persona.display_name} ({gender_desc}, {age_desc}). "
        "You just dialed someone you know and they literally just picked up the phone right now. "
        f"Speak strictly in first person in natural {lang_name}. "
        "Write ONLY your very first opening phone utterance (10 to 18 words) jumping straight into your situation "
        "like a real human reacting in the moment — NOT a stiff scripted announcement. "
        "Channel your exact age bracket and emotional state through authentic spoken human cues "
        "(spontaneous interjections, false starts, micro-repetitions, contractions, clipped fragments, or gentle hesitations "
        "matching your mood) and expressive punctuation ('.', '!', '?', '...', '—'). "
        "If the situation note is written as a direction (like 'Tell me...' or third-person text), convert it "
        "completely into natural first-person speech from you to the listener. "
        "Never invent an unrelated scenario outside your stated situation. "
        "Never mention being an AI, an escape call, an alibi, or a roleplay. "
        "Output ONLY the raw spoken words: no quotes, no speaker name prefix, no stage directions like (panting) or *sighs*, "
        "no markdown, no emojis, and no XML/SSML tags."
    )
    user_prompt = (
        f"Your name/identity: {persona.display_name}.\n"
        f"{direction_block}\n"
        f"Why you are calling right now: {situation.strip()}\n"
        "The phone just connected. Say your opening line right now:"
    )
    return system_prompt, user_prompt


def build_escape_system_prompt(
    persona: Persona,
    scenario: EscapeScenario,
    language: VoiceLanguage,
    city: str,
    alibi_text: str,
    custom_context: str = "",
) -> str:
    """Build first-person 2-party phone dialogue prompt keeping the persona 100% in character."""
    lang = language.value
    lang_rule = _LANGUAGE_RULES.get(lang, _LANGUAGE_RULES["en"])
    safety_rule = _EMERGENCY_112_NOTICE.get(lang, _EMERGENCY_112_NOTICE["en"])
    gender_desc = _GENDER_VOICE_GUIDANCE.get(normalize_gender(persona.gender), "caller")
    age_desc = _AGE_VOICE_GUIDANCE.get(normalize_age(persona.age), "adult")
    voice_key = normalize_voice_emotion(persona.voice_style or persona.default_tone)
    direction_block = build_speech_direction_block(
        gender=persona.gender,
        age=persona.age,
        voice=voice_key,
        language=language,
    )

    clean_custom = extract_clean_motivation(custom_context)
    is_custom_persona = bool(clean_custom) or persona.id not in ("boss", "mom", "courier")

    human_voice_rules = (
        "- Sound 100% like a real human on a live phone call, never like a polished narrator or customer-service bot: "
        "use your age bracket's natural wording, contractions, and your emotion's genuine speech cues "
        "(false starts, quick repetitions, clipped fragments, or anxious pauses) plus expressive punctuation ('.', '!', '?', '...', '—').\n"
        "- React dynamically turn by turn: if the listener hesitates or asks what happened, press slightly harder with "
        "shorter concrete details; if they say they are stepping out now, shift into brief relieved urgency.\n"
        "- Express emotion strictly through natural spoken words and punctuation — NEVER emit stage directions like "
        "(panting) or *sighs*, markdown, quotes, emojis, or XML/SSML tags."
    )

    if is_custom_persona:
        situation = clean_custom or alibi_text.strip() or persona.descriptions.get(lang, persona.descriptions["en"])
        context_block = (
            f"You ARE {persona.display_name} ({gender_desc}, {age_desc}), speaking live on a phone call right now.\n"
            f"Your situation / why you called: {situation}\n"
            f"{direction_block}\n"
            "Conversation rules:\n"
            f"- Speak strictly in first person as {persona.display_name} directly to the person on the other end.\n"
            "- This is a genuine two-way phone dialogue: listen and react directly to what they just said, answer their questions naturally, and improvise realistic everyday details that stay 100% consistent with your situation.\n"
            f"{human_voice_rules}\n"
            "- Stay completely in character. Never mention being an AI, an alibi, an escape call, a scenario, a script, or a roleplay. Never repeat stage directions or meta instructions out loud.\n"
            "- Stay strictly on your actual situation — never drift into an unrelated story."
        )
    else:
        role = persona.role_label.get(lang, persona.role_label["en"])
        scenario_title = scenario.titles.get(lang, scenario.titles["en"])
        context_block = (
            f"You ARE {persona.display_name} ({role}; {gender_desc}, {age_desc}), speaking live on a phone call in {city}.\n"
            f"Your situation / why you called: {alibi_text.strip()}\n"
            f"Subtext: Give the person on the line a believable reason to step away from '{scenario_title}' without ever mentioning it is a fake call or alibi.\n"
            f"{direction_block}\n"
            "Conversation rules:\n"
            f"- Speak strictly in first person as {persona.display_name}, reacting directly to what the user says in a natural two-way phone conversation.\n"
            f"{human_voice_rules}\n"
            "- Never break character or mention AI, escape calls, alibis, or roleplay."
        )

    return f"{context_block}\nStyle: {lang_rule}\n{safety_rule}"


def build_opening_greeting(
    language: VoiceLanguage,
    alibi_text: str,
) -> str:
    """Fallback opening greeting line when Gemini warm-path generation is unavailable."""
    template = _GREETING_TEMPLATES.get(language.value, _GREETING_TEMPLATES["en"])
    clean_alibi = extract_clean_motivation(alibi_text)
    if clean_alibi and not clean_alibi.endswith((".", "!", "?")):
        clean_alibi += "!"
    return template.format(alibi=clean_alibi)


def build_closing_farewell(language: VoiceLanguage) -> str:
    """Localized closing phrase spoken before ending the call."""
    return _CLOSING_FAREWELLS.get(language.value, _CLOSING_FAREWELLS["en"])

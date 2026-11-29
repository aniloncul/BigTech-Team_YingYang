from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    select,
    text,
)
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.domain.entities import EscapeScenario, Persona, VoiceLanguage
from app.voice.voice_profile import (
    normalize_age,
    normalize_gender,
    normalize_voice_emotion,
    resolve_catalog_voice_id,
    resolve_voice_ids_for_profile,
)


class Base(DeclarativeBase):
    """Declarative base for Lifeline ORM models."""


class UserModel(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    auth_provider: Mapped[str] = mapped_column(String(32), nullable=False, default="dev")
    external_subject: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False, default="Lifeline User")
    user_hash: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    callers_seeded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )

    phones: Mapped[list[PhoneNumberModel]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    consents: Mapped[ConsentModel | None] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    calls: Mapped[list[CallModel]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    custom_callers: Mapped[list[CustomCallerModel]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class CustomCallerModel(Base):
    __tablename__ = "custom_callers"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    gender: Mapped[str] = mapped_column(String(16), nullable=False, default="FEMALE")
    age: Mapped[str] = mapped_column(String(16), nullable=False, default="20S")
    voice: Mapped[str] = mapped_column(String(24), nullable=False, default="PANICKED")
    motivation: Mapped[str] = mapped_column(Text, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    user: Mapped[UserModel] = relationship(back_populates="custom_callers")


class PhoneNumberModel(Base):
    __tablename__ = "phone_numbers"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    e164: Mapped[str] = mapped_column(String(24), nullable=False)
    masked: Mapped[str] = mapped_column(String(32), nullable=False)
    verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verify_request_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )

    user: Mapped[UserModel] = relationship(back_populates="phones")


class ConsentModel(Base):
    __tablename__ = "consents"

    user_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    telemetry_metrics: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    transcript_storage: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    web_grounding: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    user: Mapped[UserModel] = relationship(back_populates="consents")


class CallModel(Base):
    __tablename__ = "calls"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_hash: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    phone_e164: Mapped[str] = mapped_column(String(24), nullable=False)
    phone_masked: Mapped[str] = mapped_column(String(32), nullable=False)
    persona_id: Mapped[str] = mapped_column(String(64), nullable=False)
    scenario_id: Mapped[str] = mapped_column(String(64), nullable=False)
    language: Mapped[str] = mapped_column(String(8), nullable=False, default="de")
    kind: Mapped[str] = mapped_column(String(32), nullable=False, default="escape")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="scheduled")
    city: Mapped[str] = mapped_column(String(120), nullable=False, default="Berlin")
    custom_context: Mapped[str] = mapped_column(Text, nullable=False, default="")
    alibi_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    delay_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    caller_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    caller_gender: Mapped[str | None] = mapped_column(String(16), nullable=True)
    caller_age: Mapped[str | None] = mapped_column(String(16), nullable=True)
    caller_voice: Mapped[str | None] = mapped_column(String(24), nullable=True)
    caller_motivation: Mapped[str | None] = mapped_column(Text, nullable=True)
    vonage_call_uuid: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    end_reason: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped[UserModel] = relationship(back_populates="calls")
    transcript_turns: Mapped[list[TranscriptTurnModel]] = relationship(
        back_populates="call", cascade="all, delete-orphan"
    )


class TranscriptTurnModel(Base):
    __tablename__ = "transcript_turns"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    call_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("calls.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    turn_index: Mapped[int] = mapped_column(Integer, nullable=False)
    speaker: Mapped[str] = mapped_column(String(16), nullable=False)
    language: Mapped[str] = mapped_column(String(8), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    clipped_by_barge_in: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    played_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )

    call: Mapped[CallModel] = relationship(back_populates="transcript_turns")


# ---------------------------------------------------------------------------
# Seeded Catalog: 3 Personas & 3 Escape Scenarios across all 5 languages
# ---------------------------------------------------------------------------

PERSONAS_CATALOG: tuple[Persona, ...] = (
    Persona(
        id="boss",
        slug="boss",
        display_name="Marcus Weber",
        role_label={
            "en": "Team Lead",
            "de": "Teamleiter",
            "fr": "Chef d'équipe",
            "pt": "Líder de Equipe",
            "es": "Jefe de Equipo",
        },
        descriptions={
            "en": "Calm, urgent team lead calling about a production blocker that needs your sign-off.",
            "de": "Ruhiger, aber dringender Teamleiter wegen eines akuten Produktionsproblems.",
            "fr": "Responsable calme mais pressé qui appelle pour un blocage urgent en production.",
            "pt": "Líder de equipe calmo e urgente ligando sobre um problema crítico em produção.",
            "es": "Jefe de equipo tranquilo pero urgente llamando por un incidente crítico.",
        },
        voice_ids={
            "en": "3jUdJyOi9pgbxBTK",  # Arthur — Deep serious authoritative Middle-age Male (en-us)
            "de": "fTETn2OlOrVeONYO",  # Torben — Deep resonant firm Middle-age Male (de-de telephony)
            "fr": "D-IpHY1UI0iX9xQD",  # Mathieu — Assertive executive Middle-age Male (fr-fr)
            "pt": "qDeAnE4L4bk0BRz1",  # Marcelo — Low grounded firm Middle-age Male (pt-br telephony)
            "es": "R3L8t75ZEoZCPUA9",  # Daniel — Confident low-pitched Middle-age Male (es-es)
        },
        default_tone="professional_urgent",
        gender="MALE",
        age="40S",
        voice_style="URGENT",
    ),
    Persona(
        id="mom",
        slug="mom",
        display_name="Sabine",
        role_label={
            "en": "Mom",
            "de": "Mama",
            "fr": "Maman",
            "pt": "Mãe",
            "es": "Mamá",
        },
        descriptions={
            "en": "Warm, slightly worried parent calling about an unexpected spare-key or home issue.",
            "de": "Herzliche, leicht besorgte Mutter wegen eines spontanen Problems zu Hause.",
            "fr": "Maman chaleureuse et un peu inquiète qui appelle pour un imprévu à la maison.",
            "pt": "Mãe carinhosa e um pouco preocupada ligando sobre um imprevisto em casa.",
            "es": "Mamá cercana y algo preocupada llamando por un imprevisto en casa.",
        },
        voice_ids={
            "en": "3SSLMXI3XGYTAilZ",  # Marguerite — Warm resonant Older Adult Female (en-us)
            "de": "McoCW1N82oJr7PrZ",  # Kerstin — Velvety warm Older Adult Female (de-de)
            "fr": "oG9P9sNiiGi4LVMh",  # Sylvie — Reassuring velvety Older Adult Female (fr-fr)
            "pt": "dpjLZoqEE3cCR1PM",  # Tatiana — Resonant empathic Older Adult Female (pt-br)
            "es": "aTmWeARb5GKwOfno",  # Rosalba — Warm chest-resonant Older Adult Female (es-mx)
        },
        default_tone="warm_concerned",
        gender="FEMALE",
        age="50S+",
        voice_style="WORRIED",
    ),
    Persona(
        id="courier",
        slug="courier",
        display_name="Lukas (Express Courier)",
        role_label={
            "en": "Express Courier",
            "de": "Kurierdienst",
            "fr": "Livreur Express",
            "pt": "Entregador Expresso",
            "es": "Mensajero Exprés",
        },
        descriptions={
            "en": "Direct delivery driver waiting outside with a signature-required parcel.",
            "de": "Direkter Paketbote vor der Tür, der dringend deine Unterschrift braucht.",
            "fr": "Livreur express devant la porte qui a besoin de votre signature immédiatement.",
            "pt": "Entregador aguardando na porta precisando de assinatura imediata.",
            "es": "Repartidor en la puerta que necesita tu firma urgentemente.",
        },
        voice_ids={
            "en": "dME3IWyZBvmh1n1q",  # Toby — Sparky fast efficient Middle-age Male (en-gb)
            "de": "SKaMrKh4pNVD5dLg",  # Arne — Quick direct Middle-age Male (de-de telephony)
            "fr": "zUZZyO5dnCURpUJZ",  # Sacha — Energetic punchy Middle-age Male (fr-fr)
            "pt": "Qit9Oc9fEO9yXsVw",  # Caio — Sparky fast efficient Middle-age Male (pt-br)
            "es": "q1otJ4kEVVMIgFqH",  # Joel — Quick crisp Middle-age Male (es-mx telephony)
        },
        default_tone="brisk_practical",
        gender="MALE",
        age="30S",
        voice_style="RUSHED",
    ),
)

ESCAPE_SCENARIOS_CATALOG: tuple[EscapeScenario, ...] = (
    EscapeScenario(
        id="boring_meeting",
        slug="boring_meeting",
        titles={
            "en": "Boring / Endless Meeting",
            "de": "Endloses Meeting verlassen",
            "fr": "Quitter une réunion interminable",
            "pt": "Sair de uma reunião interminável",
            "es": "Salir de una reunión interminable",
        },
        urgency_level="high",
        default_alibi_prompts={
            "en": "The release pipeline is blocked and requires your immediate approval on Slack.",
            "de": "Das Deployment steckt fest und wir brauchen sofort deine Freigabe.",
            "fr": "Le déploiement est bloqué et nécessite votre validation immédiate.",
            "pt": "O deploy travou e precisamos da sua aprovação imediata agora.",
            "es": "El despliegue está bloqueado y necesitamos tu aprobación inmediata.",
        },
    ),
    EscapeScenario(
        id="bad_date",
        slug="bad_date",
        titles={
            "en": "Awkward Date Exit",
            "de": "Unangenehmes Date beenden",
            "fr": "Échapper à un rendez-vous gênant",
            "pt": "Sair de um encontro desconfortável",
            "es": "Salir de una cita incómoda",
        },
        urgency_level="high",
        default_alibi_prompts={
            "en": "Your roommate locked themselves out and needs the spare key right now.",
            "de": "Dein Mitbewohner hat sich ausgesperrt und braucht sofort den Ersatzschlüssel.",
            "fr": "Votre colocataire s'est enfermé dehors et a besoin du double des clés tout de suite.",
            "pt": "Seu colega de apartamento ficou trancado fora e precisa da chave reserva agora.",
            "es": "Tu compañero de piso se quedó fuera y necesita la llave de repuesto ahora.",
        },
    ),
    EscapeScenario(
        id="unwanted_chat",
        slug="unwanted_chat",
        titles={
            "en": "Unwanted Small Talk",
            "de": "Unangenehmes Gespräch beenden",
            "fr": "Couper court à une discussion",
            "pt": "Encerrar conversa indesejada",
            "es": "Terminar charla incómoda",
        },
        urgency_level="medium",
        default_alibi_prompts={
            "en": "A courier is waiting downstairs with an urgent registered parcel.",
            "de": "Ein Kurier steht unten mit einem wichtigen Einschreiben und kann nicht warten.",
            "fr": "Un coursier attend en bas avec un colis recommandé urgent.",
            "pt": "Um entregador está esperando lá embaixo com uma encomenda urgente.",
            "es": "Un mensajero espera abajo con un paquete certificado urgente.",
        },
    ),
)

PERSONAS_BY_ID: dict[str, Persona] = {p.id: p for p in PERSONAS_CATALOG}
SCENARIOS_BY_ID: dict[str, EscapeScenario] = {s.id: s for s in ESCAPE_SCENARIOS_CATALOG}


def get_persona(persona_id: str) -> Persona:
    persona = PERSONAS_BY_ID.get(persona_id)
    if not persona:
        raise ValueError(f"Unknown persona_id '{persona_id}'")
    return persona


def get_scenario(scenario_id: str) -> EscapeScenario:
    scenario = SCENARIOS_BY_ID.get(scenario_id)
    if not scenario:
        raise ValueError(f"Unknown scenario_id '{scenario_id}'")
    return scenario


def resolve_voice_id(persona: Persona, language: VoiceLanguage) -> str:
    return persona.voice_ids.get(language.value, persona.voice_ids["en"])


DEFAULT_BACKROOMS_CALLERS: tuple[dict[str, str], ...] = (
    {
        "name": "MOM",
        "gender": "FEMALE",
        "age": "50S+",
        "voice": "WORRIED",
        "motivation": "Dog ate something off the counter — come over now",
    },
    {
        "name": "CHLOE (ROOMMATE)",
        "gender": "FEMALE",
        "age": "20S",
        "voice": "PANICKED",
        "motivation": "Locked myself out in pajamas with melting groceries",
    },
    {
        "name": "MARCUS (BOSS)",
        "gender": "MALE",
        "age": "40S",
        "voice": "URGENT",
        "motivation": "Client deck broke — need you on a call in 10 mins",
    },
    {
        "name": "DAVE (DELIVERY)",
        "gender": "MALE",
        "age": "30S",
        "voice": "RUSHED",
        "motivation": "Downstairs with your couch — 10 mins to sign",
    },
)


def _voice_ids_for_profile(gender: str, age: str, voice: str) -> dict[str, str]:
    return resolve_voice_ids_for_profile(gender=gender, age=age, voice=voice)


def resolve_preview_voice_id(
    gender: str, age: str, voice: str, language: VoiceLanguage = VoiceLanguage.EN
) -> str:
    return resolve_catalog_voice_id(gender=gender, age=age, voice=voice, language=language)


def build_dynamic_persona_from_caller(
    *,
    caller_id: str,
    name: str,
    gender: str,
    age: str,
    voice: str,
    motivation: str,
) -> Persona:
    clean_name = name.strip() or "BACKROOMS CALLER"
    clean_voice = normalize_voice_emotion(voice)
    clean_gender = normalize_gender(gender)
    clean_age = normalize_age(age)
    role_desc = f"{clean_gender} · {clean_age} · {clean_voice}"
    summary = motivation.strip() or "Urgent personal matter requiring immediate exit."
    return Persona(
        id=caller_id,
        slug=caller_id,
        display_name=clean_name,
        role_label={
            "en": role_desc,
            "de": role_desc,
            "fr": role_desc,
            "pt": role_desc,
            "es": role_desc,
        },
        descriptions={
            "en": summary,
            "de": summary,
            "fr": summary,
            "pt": summary,
            "es": summary,
        },
        voice_ids=_voice_ids_for_profile(clean_gender, clean_age, clean_voice),
        default_tone=clean_voice.lower(),
        gender=clean_gender,
        age=clean_age,
        voice_style=clean_voice,
    )


def resolve_call_persona(call: CallModel) -> Persona:
    if call.caller_name:
        return build_dynamic_persona_from_caller(
            caller_id=call.persona_id,
            name=call.caller_name,
            gender=call.caller_gender or "NEUTRAL",
            age=call.caller_age or "30S",
            voice=call.caller_voice or "URGENT",
            motivation=call.caller_motivation or call.custom_context or call.alibi_text,
        )
    return get_persona(call.persona_id)


class DatabaseManager:
    """Manages async SQLAlchemy engine and session lifecycle."""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
        self.engine: AsyncEngine = create_async_engine(
            database_url,
            echo=False,
            pool_pre_ping=not database_url.startswith("sqlite"),
            connect_args=connect_args,
        )
        self.session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
            bind=self.engine,
            expire_on_commit=False,
            autoflush=False,
        )

    async def init_models(self) -> None:
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            if self.database_url.startswith("sqlite"):
                await self._migrate_sqlite_columns(conn)

    async def _migrate_sqlite_columns(self, conn: Any) -> None:
        migrations: dict[str, list[tuple[str, str]]] = {
            "users": [("callers_seeded", "BOOLEAN NOT NULL DEFAULT 0")],
            "calls": [
                ("caller_name", "VARCHAR(120)"),
                ("caller_gender", "VARCHAR(16)"),
                ("caller_age", "VARCHAR(16)"),
                ("caller_voice", "VARCHAR(24)"),
                ("caller_motivation", "TEXT"),
            ],
        }
        for table, columns in migrations.items():
            res = await conn.execute(text(f"PRAGMA table_info({table})"))
            existing = {row[1] for row in res.fetchall()}
            for col_name, col_def in columns:
                if col_name not in existing:
                    await conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_def}"))

    async def close(self) -> None:
        await self.engine.dispose()

    async def session(self) -> AsyncIterator[AsyncSession]:
        async with self.session_factory() as sess:
            yield sess


async def ensure_user_consents(session: AsyncSession, user_id: str) -> ConsentModel:
    """Fetch or create default GDPR consent settings for a user."""
    result = await session.execute(select(ConsentModel).where(ConsentModel.user_id == user_id))
    consent = result.scalar_one_or_none()
    if consent is None:
        consent = ConsentModel(
            user_id=user_id,
            telemetry_metrics=True,
            transcript_storage=False,
            web_grounding=True,
        )
        session.add(consent)
        await session.flush()
    return consent


async def ensure_user_callers(session: AsyncSession, user: UserModel) -> list[CustomCallerModel]:
    """Return user's custom Backrooms callers, seeding the 4 Figma defaults once."""
    if not user.callers_seeded:
        existing_res = await session.execute(
            select(CustomCallerModel).where(CustomCallerModel.user_id == user.id)
        )
        if not existing_res.scalars().all():
            for idx, item in enumerate(DEFAULT_BACKROOMS_CALLERS):
                session.add(
                    CustomCallerModel(
                        user_id=user.id,
                        name=item["name"],
                        gender=item["gender"],
                        age=item["age"],
                        voice=item["voice"],
                        motivation=item["motivation"],
                        sort_order=idx,
                    )
                )
        user.callers_seeded = True
        await session.flush()

    res = await session.execute(
        select(CustomCallerModel)
        .where(CustomCallerModel.user_id == user.id)
        .order_by(CustomCallerModel.sort_order.asc(), CustomCallerModel.created_at.asc())
    )
    return list(res.scalars().all())

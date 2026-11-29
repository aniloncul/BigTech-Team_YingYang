from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from app.domain.ports import LLMStreamChunk, LLMUsageSnapshot
from app.voice.chunker import AdaptiveSentenceChunker, sanitize_for_speech
from app.voice.clock import TurnClock
from app.voice.speculative_turn_manager import SpeculativeState, SpeculativeTurnManager


def test_sanitize_strips_markdown_bullets_and_emojis() -> None:
    raw = "## **Hey** there! 🚀\n- Please *step* outside `now`."
    cleaned = sanitize_for_speech(raw)
    assert "**" not in cleaned
    assert "`" not in cleaned
    assert "##" not in cleaned
    assert "🚀" not in cleaned
    assert "- " not in cleaned
    assert "Hey" in cleaned
    assert "step" in cleaned


def test_chunker_emits_first_chunk_early_at_5_to_7_words_and_sentences_after() -> None:
    chunker = AdaptiveSentenceChunker(min_first_words=5, max_first_words=7)

    assert chunker.feed("Hey ") == []
    assert chunker.feed("sorry to interrupt ") == []
    # Reaching 5-7 words with trailing space triggers early first TTS flush chunk.
    first = chunker.feed("right now ")
    assert len(first) == 1
    assert 5 <= len(first[0].split()) <= 7
    assert chunker.first_chunk_emitted is True

    # Subsequent chunks wait for natural sentence boundaries.
    assert chunker.feed("can you grab your ") == []
    second = chunker.feed("coat please? And call ")
    assert second == ["can you grab your coat please?"]
    tail = chunker.flush()
    assert tail == ["And call"]


def test_chunker_emits_first_chunk_on_early_punctuation() -> None:
    chunker = AdaptiveSentenceChunker(min_first_words=5, max_first_words=7)
    chunks = chunker.feed("Wait, are you free? Let's leave now.")
    assert chunks == ["Wait, are you free?", "Let's leave now."]


def test_chunker_splits_panicked_em_dash_clause_boundaries() -> None:
    chunker = AdaptiveSentenceChunker(min_first_words=5, max_first_words=7)
    # Two words before em-dash should wait (does not split prematurely on 'Oh god — ').
    assert chunker.feed("Oh god — ") == []
    chunker.reset()

    # Three+ spoken words before em-dash splits cleanly during streaming even after an earlier comma ('Wait,').
    first = chunker.feed("Wait, oh my god — ")
    assert first == ["Wait, oh my god —"]
    second = chunker.feed("get outside right now!")
    assert second == ["get outside right now!"]


async def test_speculative_vad_commit_saves_latency() -> None:
    committed: list[LLMStreamChunk] = []

    async def fake_llm(prompt: str) -> AsyncIterator[LLMStreamChunk]:
        await asyncio.sleep(0.025)
        yield LLMStreamChunk(text_delta="Sure, grab your coat ")
        await asyncio.sleep(0.01)
        yield LLMStreamChunk(text_delta="and step outside.")
        yield LLMStreamChunk(is_final=True, usage=LLMUsageSnapshot(output_tokens=7))

    async def on_chunk(chunk: LLMStreamChunk) -> None:
        committed.append(chunk)

    mgr = SpeculativeTurnManager(
        llm_stream_factory=fake_llm,
        on_chunk=on_chunk,
        speculative_threshold=0.60,
        commit_threshold=0.88,
        abort_threshold=0.40,
    )

    # Stage 1: >= 0.60 launches speculative LLM stream without committing to TTS yet.
    d1 = await mgr.on_vad_probability(0.64, "Yes I am leaving now")
    assert d1.state == SpeculativeState.SPECULATING
    assert d1.speculative_triggered is True
    assert len(committed) == 0

    await asyncio.sleep(0.04)
    assert mgr.buffered_count >= 1
    assert len(committed) == 0  # still buffered until >= 0.88

    # Stage 2: >= 0.88 commits buffered tokens directly to TTS & records savings.
    d2 = await mgr.on_vad_probability(0.91, "Yes I am leaving now")
    assert d2.state == SpeculativeState.COMMITTED
    assert d2.speculative_hit is True
    assert d2.speculative_saved_ms > 20.0

    await mgr.wait_turn_done()
    assert "".join(c.text_delta for c in committed) == "Sure, grab your coat and step outside."


async def test_speculative_vad_aborts_cleanly_when_speech_resumes() -> None:
    committed: list[LLMStreamChunk] = []

    async def slow_llm(_prompt: str) -> AsyncIterator[LLMStreamChunk]:
        await asyncio.sleep(0.05)
        yield LLMStreamChunk(text_delta="Should not commit")
        yield LLMStreamChunk(is_final=True)

    async def on_chunk(chunk: LLMStreamChunk) -> None:
        committed.append(chunk)

    mgr = SpeculativeTurnManager(llm_stream_factory=slow_llm, on_chunk=on_chunk)

    d1 = await mgr.on_vad_probability(0.65, "Hold on")
    assert d1.state == SpeculativeState.SPECULATING

    # Caller resumes speaking -> inactivity_prob drops below 0.40.
    d2 = await mgr.on_vad_probability(0.20, "Hold on I meant")
    assert d2.state == SpeculativeState.IDLE
    assert d2.speculative_aborted is True
    assert mgr.speculative_aborted_count == 1
    assert committed == []


def test_turn_clock_records_monotonic_spans() -> None:
    clock = TurnClock(call_id="c1", turn_id="t1", user_hash="uh1")
    clock.start_span("llm_ttft", provider="gemini")
    clock.mark("m1")
    span = clock.end_span("llm_ttft")
    assert span is not None
    assert span.duration_ms >= 0.0
    assert span.provider == "gemini"
    assert len(clock.spans) == 1

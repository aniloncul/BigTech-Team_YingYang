from __future__ import annotations

import re

# Strip markdown formatting, bullet prefixes, and emojis for clean spoken TTS synthesis.
_MARKDOWN_INLINE_RE = re.compile(r"(\*\*|__|\*|_|`+|~~)")
_MARKDOWN_HEADING_RE = re.compile(r"(?m)^\s{0,3}(?:#{1,6}\s+|[-*•+]\s+|\d+\.\s+)")
_EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001F9FF"
    "\U0001FA00-\U0001FAFF"
    "\U00002600-\U000027BF"
    "\U0000FE00-\U0000FE0F"
    "\U0000200D"
    "]+",
    flags=re.UNICODE,
)
_SENTENCE_END_RE = re.compile(r"([.!?]+(?:\s+|$))")
_SOFT_PUNCT_RE = re.compile(r"([,;:]+(?:\s+|$)|\s*[—–](?:\s+|$))")
_WHITESPACE_RE = re.compile(r"\s+")


def _count_spoken_words(text: str) -> int:
    return sum(1 for tok in text.split() if any(ch.isalnum() for ch in tok))


def sanitize_for_speech(text: str) -> str:
    """Remove markdown syntax, list markers, and emojis from LLM text."""
    cleaned = _MARKDOWN_HEADING_RE.sub("", text)
    cleaned = _MARKDOWN_INLINE_RE.sub("", cleaned)
    cleaned = _EMOJI_RE.sub("", cleaned)
    return cleaned


class AdaptiveSentenceChunker:
    """Low-latency chunker emitting the first speech chunk at 5-7 words or first punctuation.

    Subsequent chunks wait for natural sentence boundaries so intonation stays natural
    while the first chunk triggers an immediate Gradium TTS `flush`.
    """

    def __init__(self, min_first_words: int = 5, max_first_words: int = 7) -> None:
        self.min_first_words = min_first_words
        self.max_first_words = max_first_words
        self._buffer: str = ""
        self.first_chunk_emitted: bool = False

    def reset(self) -> None:
        self._buffer = ""
        self.first_chunk_emitted = False

    def feed(self, delta: str) -> list[str]:
        """Consume a streaming LLM text delta and return ready-to-synthesize chunks."""
        if not delta:
            return []
        self._buffer += sanitize_for_speech(delta)
        emitted: list[str] = []

        while True:
            if not self.first_chunk_emitted:
                chunk = self._try_pop_first_chunk()
            else:
                chunk = self._try_pop_sentence_chunk()

            if chunk is None:
                break
            normalized = _WHITESPACE_RE.sub(" ", chunk).strip()
            if normalized:
                emitted.append(normalized)
                self.first_chunk_emitted = True

        return emitted

    def flush(self) -> list[str]:
        """Flush any remaining buffered text at end of LLM stream."""
        remaining = _WHITESPACE_RE.sub(" ", self._buffer).strip()
        self._buffer = ""
        if not remaining:
            return []
        self.first_chunk_emitted = True
        return [remaining]

    def _try_pop_first_chunk(self) -> str | None:
        # 1. Strong sentence punctuation anywhere with at least 1 word.
        sent_match = _SENTENCE_END_RE.search(self._buffer)
        if sent_match:
            end_idx = sent_match.end()
            candidate = self._buffer[:end_idx]
            if candidate.strip():
                self._buffer = self._buffer[end_idx:]
                return candidate

        # 2. Soft punctuation (, ; : — –) once at least 3 spoken words are accumulated.
        for soft_match in _SOFT_PUNCT_RE.finditer(self._buffer):
            end_idx = soft_match.end()
            candidate = self._buffer[:end_idx]
            if _count_spoken_words(candidate) >= 3:
                self._buffer = self._buffer[end_idx:]
                return candidate

        # 3. Aggressive word-count boundary (5-7 words) on trailing whitespace.
        # Requiring trailing whitespace prevents cutting the last word mid-token.
        if self._buffer and self._buffer[-1].isspace():
            words = self._buffer.split()
            if len(words) >= self.min_first_words:
                take_count = min(len(words), self.max_first_words)
                chunk_words = words[:take_count]
                rest_words = words[take_count:]
                self._buffer = (" ".join(rest_words) + " ") if rest_words else ""
                return " ".join(chunk_words)

        return None

    def _try_pop_sentence_chunk(self) -> str | None:
        sent_match = _SENTENCE_END_RE.search(self._buffer)
        if sent_match:
            # Ensure we don't split inside a decimal or single-letter abbreviation unless trailing space exists.
            end_idx = sent_match.end()
            candidate = self._buffer[:end_idx]
            if candidate.strip():
                self._buffer = self._buffer[end_idx:]
                return candidate

        # Also split on clause punctuation when buffer grows long (>= 10 spoken words) to cap tail latency.
        if _count_spoken_words(self._buffer) >= 10:
            for soft_match in _SOFT_PUNCT_RE.finditer(self._buffer):
                end_idx = soft_match.end()
                candidate = self._buffer[:end_idx]
                if _count_spoken_words(candidate) >= 5:
                    self._buffer = self._buffer[end_idx:]
                    return candidate

        return None

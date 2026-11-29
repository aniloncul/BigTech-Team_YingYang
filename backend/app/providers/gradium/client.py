from __future__ import annotations

import array
import asyncio
import base64
import contextlib
import json
import logging
from collections.abc import AsyncIterator
from typing import Any

import websockets

from app.domain.entities import VoiceLanguage
from app.domain.ports import (
    SpeechProvider,
    STTEvent,
    STTStreamSession,
    TTSAudioChunk,
    TTSStreamSession,
    WordTimestamp,
)

logger = logging.getLogger("uvicorn.error")


def _upsample_16k_to_24k_pcm(pcm_16k: bytes) -> bytes:
    """Fast exact 2:3 linear-interpolation upsampler for 16-bit LE mono PCM (16 kHz -> 24 kHz)."""
    usable_len = len(pcm_16k) & ~1
    if usable_len < 2:
        return pcm_16k
    src = array.array("h")
    src.frombytes(pcm_16k[:usable_len])
    n = len(src)
    out = array.array("h")
    i = 0
    while i + 1 < n:
        s0 = src[i]
        s1 = src[i + 1]
        s2 = src[i + 2] if i + 2 < n else s1
        # Map 2 input samples [0, 1] -> 3 output samples at positions 0, 2/3, 4/3
        out.append(s0)
        out.append((s0 + 2 * s1) // 3)
        out.append((2 * s1 + s2) // 3)
        i += 2
    if i < n:
        out.append(src[i])
        out.append(src[i])
    return out.tobytes()


class GradiumSTTStream(STTStreamSession):
    """Real-time Gradium EU ASR WebSocket stream (auto-upsamples 16 kHz Vonage PCM -> 24 kHz ASR)."""

    def __init__(
        self,
        ws_url: str,
        api_key: str,
        language: VoiceLanguage,
        sample_rate: int = 16000,
        commit_threshold: float = 0.80,
    ) -> None:
        self._ws_url = ws_url
        self._api_key = api_key
        self._language = language
        self._sample_rate = sample_rate
        self._commit_threshold = commit_threshold
        self._server_sample_rate = 24000
        self._ws: Any = None
        self._events_queue: asyncio.Queue[STTEvent | None] = asyncio.Queue()
        self._reader_task: asyncio.Task[None] | None = None
        self._closed = False
        self._utterance_words: list[str] = []

    async def connect(self) -> None:
        self._ws = await websockets.connect(
            self._ws_url,
            additional_headers={"x-api-key": self._api_key},
            ping_interval=20,
            ping_timeout=10,
            open_timeout=10,
        )
        setup_payload = {
            "type": "setup",
            "model_name": "default",
            "input_format": "pcm",
            "json_config": {"language": self._language.value},
        }
        await self._ws.send(json.dumps(setup_payload))

        # Wait briefly for Gradium's `ready` frame so we know the exact expected ASR sample_rate.
        try:
            raw_ready = await asyncio.wait_for(self._ws.recv(), timeout=5.0)
            if isinstance(raw_ready, str):
                ready_msg = json.loads(raw_ready)
                if ready_msg.get("type") == "ready":
                    self._server_sample_rate = int(ready_msg.get("sample_rate", 24000))
                    logger.info(
                        "Gradium ASR ready: lang=%s input_sr=%s server_sr=%s",
                        self._language.value,
                        self._sample_rate,
                        self._server_sample_rate,
                    )
                elif ready_msg.get("type") == "error":
                    logger.error("Gradium ASR setup error: %s", ready_msg)
        except Exception as exc:
            logger.warning("Gradium ASR ready wait fallback: %s", exc)

        self._reader_task = asyncio.create_task(self._read_loop())

    async def send_audio(self, pcm_chunk: bytes) -> None:
        if self._closed or self._ws is None or not pcm_chunk:
            return
        outbound_pcm = (
            _upsample_16k_to_24k_pcm(pcm_chunk)
            if self._sample_rate == 16000 and self._server_sample_rate == 24000
            else pcm_chunk
        )
        payload = {
            "type": "audio",
            "audio": base64.b64encode(outbound_pcm).decode("ascii"),
        }
        try:
            await self._ws.send(json.dumps(payload))
        except Exception as exc:
            logger.warning("Gradium ASR send_audio failed: %s", exc)

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._ws is not None:
            with contextlib.suppress(Exception):
                await self._ws.send(json.dumps({"type": "end_of_stream"}))
            with contextlib.suppress(Exception):
                await self._ws.close()
        if self._reader_task is not None and not self._reader_task.done():
            self._reader_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._reader_task
        await self._events_queue.put(None)

    async def events(self) -> AsyncIterator[STTEvent]:
        while True:
            item = await self._events_queue.get()
            if item is None:
                break
            yield item

    async def _read_loop(self) -> None:
        try:
            async for raw_msg in self._ws:
                if isinstance(raw_msg, bytes):
                    continue
                msg = json.loads(raw_msg)
                msg_type = msg.get("type", "")
                if msg_type == "step":
                    vad_items = msg.get("vad") or []
                    # Select the 1.0s horizon (falls back to 2.0s / last entry) for snappy end-of-turn detection.
                    inactivity = 0.0
                    if isinstance(vad_items, list) and vad_items:
                        by_horizon = {
                            float(v.get("horizon_s", 0.0)): float(v.get("inactivity_prob", 0.0))
                            for v in vad_items
                            if isinstance(v, dict)
                        }
                        if 1.0 in by_horizon:
                            inactivity = by_horizon[1.0]
                        elif 2.0 in by_horizon:
                            inactivity = by_horizon[2.0]
                        elif by_horizon:
                            inactivity = list(by_horizon.values())[-1]
                    elif "inactivity_prob" in msg:
                        inactivity = float(msg["inactivity_prob"])
                    await self._events_queue.put(
                        STTEvent(
                            kind="vad",
                            inactivity_prob=inactivity,
                            timestamp_ms=float(msg.get("step_idx", 0)) * 80.0,
                            raw={
                                **msg,
                                "speech_detected": inactivity < 0.35 and bool(self._utterance_words),
                            },
                        )
                    )
                    if self._utterance_words and inactivity >= self._commit_threshold:
                        utterance = " ".join(self._utterance_words).strip()
                        self._utterance_words.clear()
                        if utterance:
                            await self._events_queue.put(
                                STTEvent(
                                    kind="final",
                                    text=utterance,
                                    timestamp_ms=float(msg.get("step_idx", 0)) * 80.0,
                                    raw=msg,
                                )
                            )
                elif msg_type == "text":
                    token = str(msg.get("text", "")).strip()
                    if token:
                        self._utterance_words.append(token)
                        accumulated = " ".join(self._utterance_words)
                        await self._events_queue.put(
                            STTEvent(
                                kind="partial",
                                text=accumulated,
                                timestamp_ms=float(msg.get("start_s", 0.0)) * 1000.0,
                                raw=msg,
                            )
                        )
                elif msg_type == "end_text":
                    # Gradium ASR emits `end_text` at the end of each word; end-of-turn is signalled via VAD `step`.
                    continue
                elif msg_type == "error":
                    logger.error("Gradium ASR error event: %s", msg)
                    await self._events_queue.put(
                        STTEvent(kind="error", text=str(msg.get("message", "ASR error")), raw=msg)
                    )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.error("Gradium ASR read loop error: %s", exc)
            await self._events_queue.put(STTEvent(kind="error", text=str(exc)))
        finally:
            await self._events_queue.put(None)


class GradiumTTSStream(TTSStreamSession):
    """Real-time Gradium EU TTS WebSocket stream emitting native L16 PCM frames with `json_config`."""

    def __init__(
        self,
        ws_url: str,
        api_key: str,
        language: VoiceLanguage,
        voice_id: str,
        sample_rate: int = 16000,
        json_config: dict[str, Any] | None = None,
        model_name: str = "default",
    ) -> None:
        self._ws_url = ws_url
        self._api_key = api_key
        self._language = language
        self._voice_id = voice_id
        self._sample_rate = sample_rate
        self._json_config = dict(json_config) if json_config else None
        self._model_name = (model_name or "default").strip() or "default"
        self._ws: Any = None
        self._audio_queue: asyncio.Queue[TTSAudioChunk | None] = asyncio.Queue()
        self._reader_task: asyncio.Task[None] | None = None
        self._closed = False
        self.error_message: str | None = None

    async def connect(self) -> None:
        self._ws = await websockets.connect(
            self._ws_url,
            additional_headers={"x-api-key": self._api_key},
            ping_interval=20,
            ping_timeout=10,
            open_timeout=10,
        )
        output_fmt = (
            f"pcm_{self._sample_rate}"
            if self._sample_rate in (8000, 16000, 22050, 24000, 44100, 48000)
            else "pcm_16000"
        )
        setup_payload: dict[str, Any] = {
            "type": "setup",
            "model_name": self._model_name,
            "voice_id": self._voice_id,
            "output_format": output_fmt,
        }
        if self._json_config:
            setup_payload["json_config"] = self._json_config
        await self._ws.send(json.dumps(setup_payload))
        self._reader_task = asyncio.create_task(self._read_loop())

    async def send_text(self, text: str) -> None:
        if self._closed or self._ws is None or not text.strip():
            return
        await self._ws.send(json.dumps({"type": "text", "text": text}))

    async def flush(self) -> None:
        # Gradium EU TTS streams audio incrementally upon each `text` frame and rejects `{"type":"flush"}` (1011).
        return

    async def end_stream(self) -> None:
        if self._closed or self._ws is None:
            return
        await self._ws.send(json.dumps({"type": "end_of_stream"}))

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._ws is not None:
            with contextlib.suppress(Exception):
                await self._ws.close()
        if self._reader_task is not None and not self._reader_task.done():
            self._reader_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._reader_task
        await self._audio_queue.put(None)

    async def audio_chunks(self) -> AsyncIterator[TTSAudioChunk]:
        while True:
            item = await self._audio_queue.get()
            if item is None:
                break
            yield item

    async def _read_loop(self) -> None:
        try:
            async for raw_msg in self._ws:
                if isinstance(raw_msg, bytes):
                    await self._audio_queue.put(
                        TTSAudioChunk(pcm_bytes=raw_msg, sample_rate=self._sample_rate)
                    )
                    continue
                msg = json.loads(raw_msg)
                msg_type = msg.get("type", "")
                if msg_type == "audio":
                    b64 = msg.get("audio", "")
                    pcm = base64.b64decode(b64) if b64 else b""
                    timestamps: list[WordTimestamp] = []
                    for wt in msg.get("word_timestamps", []) or []:
                        if isinstance(wt, dict) and wt.get("word"):
                            timestamps.append(
                                WordTimestamp(
                                    word=str(wt["word"]),
                                    start_ms=float(wt.get("start_ms", wt.get("start_s", 0.0) * 1000.0)),
                                    end_ms=float(wt.get("end_ms", wt.get("stop_s", 0.0) * 1000.0)),
                                )
                            )
                    if pcm:
                        await self._audio_queue.put(
                            TTSAudioChunk(
                                pcm_bytes=pcm,
                                sample_rate=self._sample_rate,
                                word_timestamps=timestamps,
                            )
                        )
                elif msg_type == "text":
                    word = str(msg.get("text", "")).strip()
                    if word:
                        wt = WordTimestamp(
                            word=word,
                            start_ms=float(msg.get("start_s", 0.0)) * 1000.0,
                            end_ms=float(msg.get("stop_s", 0.0)) * 1000.0,
                        )
                        await self._audio_queue.put(
                            TTSAudioChunk(
                                pcm_bytes=b"",
                                sample_rate=self._sample_rate,
                                word_timestamps=[wt],
                            )
                        )
                elif msg_type == "log":
                    level = str(msg.get("level", "info")).lower()
                    log_fn = logger.warning if level in ("warning", "warn", "error") else logger.debug
                    log_fn(
                        "Gradium TTS server log (model=%s, voice=%s): %s",
                        self._model_name,
                        self._voice_id,
                        msg.get("message", msg),
                    )
                elif msg_type == "error":
                    self.error_message = str(msg.get("message") or msg.get("code") or msg)
                    logger.error(
                        "Gradium TTS error event (model=%s, voice=%s): %s",
                        self._model_name,
                        self._voice_id,
                        msg,
                    )
                    break
                elif msg_type == "end_of_stream":
                    await self._audio_queue.put(
                        TTSAudioChunk(pcm_bytes=b"", sample_rate=self._sample_rate, is_final=True)
                    )
                    break
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self.error_message = str(exc)
            logger.error(
                "Gradium TTS read loop error (model=%s, voice=%s): %s",
                self._model_name,
                self._voice_id,
                exc,
            )
        finally:
            await self._audio_queue.put(None)


class GradiumSpeechProvider(SpeechProvider):
    """EU Gradium WebSocket speech provider."""

    def __init__(
        self,
        api_key: str,
        asr_url: str = "wss://eu.api.gradium.ai/api/speech/asr",
        tts_url: str = "wss://eu.api.gradium.ai/api/speech/tts",
        commit_threshold: float = 0.80,
        tts_model: str = "gradium-tts-beta-202611",
    ) -> None:
        self.api_key = api_key
        self.asr_url = asr_url
        self.tts_url = tts_url
        self.commit_threshold = commit_threshold
        self.tts_model = (tts_model or "default").strip() or "default"

    async def open_stt_stream(
        self, language: VoiceLanguage, sample_rate: int = 16000
    ) -> STTStreamSession:
        stream = GradiumSTTStream(
            ws_url=self.asr_url,
            api_key=self.api_key,
            language=language,
            sample_rate=sample_rate,
            commit_threshold=self.commit_threshold,
        )
        await stream.connect()
        return stream

    async def _open_tts_stream_with_model(
        self,
        language: VoiceLanguage,
        voice_id: str,
        sample_rate: int,
        json_config: dict[str, Any] | None,
        model_name: str,
    ) -> GradiumTTSStream:
        stream = GradiumTTSStream(
            ws_url=self.tts_url,
            api_key=self.api_key,
            language=language,
            voice_id=voice_id,
            sample_rate=sample_rate,
            json_config=json_config,
            model_name=model_name,
        )
        await stream.connect()
        return stream

    async def open_tts_stream(
        self,
        language: VoiceLanguage,
        voice_id: str,
        sample_rate: int = 16000,
        json_config: dict[str, Any] | None = None,
        model_name: str | None = None,
    ) -> TTSStreamSession:
        resolved_model = (model_name or self.tts_model or "default").strip() or "default"
        return await self._open_tts_stream_with_model(
            language=language,
            voice_id=voice_id,
            sample_rate=sample_rate,
            json_config=json_config,
            model_name=resolved_model,
        )

    async def _synthesize_once_with_model(
        self,
        *,
        text: str,
        language: VoiceLanguage,
        voice_id: str,
        sample_rate: int,
        json_config: dict[str, Any] | None,
        model_name: str,
    ) -> tuple[bytes, str | None]:
        stream = await self._open_tts_stream_with_model(
            language=language,
            voice_id=voice_id,
            sample_rate=sample_rate,
            json_config=json_config,
            model_name=model_name,
        )
        buf = bytearray()
        try:
            await stream.send_text(text)
            await stream.end_stream()
            async for chunk in stream.audio_chunks():
                if chunk.pcm_bytes:
                    buf.extend(chunk.pcm_bytes)
            return bytes(buf), stream.error_message
        finally:
            await stream.close()

    async def synthesize_once(
        self,
        text: str,
        language: VoiceLanguage,
        voice_id: str,
        sample_rate: int = 16000,
        json_config: dict[str, Any] | None = None,
        model_name: str | None = None,
    ) -> bytes:
        used_model = (model_name or self.tts_model or "default").strip() or "default"
        pcm, error_msg = await self._synthesize_once_with_model(
            text=text,
            language=language,
            voice_id=voice_id,
            sample_rate=sample_rate,
            json_config=json_config,
            model_name=used_model,
        )
        if used_model != "default" and (error_msg or not pcm):
            logger.warning(
                "Gradium TTS model=%s failed or returned empty PCM (err=%s); retrying with model=default",
                used_model,
                error_msg,
            )
            used_model = "default"
            pcm, _ = await self._synthesize_once_with_model(
                text=text,
                language=language,
                voice_id=voice_id,
                sample_rate=sample_rate,
                json_config=json_config,
                model_name=used_model,
            )
        logger.info(
            "Gradium TTS synthesize_once model=%s voice=%s sr=%d json_config=%s chars=%d pcm_bytes=%d",
            used_model,
            voice_id,
            sample_rate,
            json_config or {},
            len(text),
            len(pcm),
        )
        return pcm

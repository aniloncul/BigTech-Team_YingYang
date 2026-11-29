from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy import signal

from app.voice.voice_profile import normalize_age, normalize_voice_emotion


@dataclass(frozen=True, slots=True)
class AudioDynamicsProfile:
    """Calibrated acoustic dynamics shaping loudness, tempo, pitch tension, and vocal effort."""

    tempo: float
    semitones: float
    max_pause_ms: float | None
    keep_pause_ms: float
    presence_db: float
    warmth_db: float
    hpf_hz: float
    lpf_hz: float | None
    target_dbfs: float


_EMOTION_DYNAMICS: dict[str, AudioDynamicsProfile] = {
    "FRANTIC": AudioDynamicsProfile(
        tempo=1.18,
        semitones=1.05,
        max_pause_ms=70.0,
        keep_pause_ms=45.0,
        presence_db=5.0,
        warmth_db=-0.5,
        hpf_hz=115.0,
        lpf_hz=None,
        target_dbfs=-11.0,
    ),
    "PANICKED": AudioDynamicsProfile(
        tempo=1.09,
        semitones=1.15,
        max_pause_ms=125.0,
        keep_pause_ms=80.0,
        presence_db=4.5,
        warmth_db=-0.5,
        hpf_hz=120.0,
        lpf_hz=None,
        target_dbfs=-11.8,
    ),
    "RUSHED": AudioDynamicsProfile(
        tempo=1.13,
        semitones=0.35,
        max_pause_ms=85.0,
        keep_pause_ms=55.0,
        presence_db=2.5,
        warmth_db=0.0,
        hpf_hz=95.0,
        lpf_hz=None,
        target_dbfs=-14.0,
    ),
    "URGENT": AudioDynamicsProfile(
        tempo=1.03,
        semitones=-0.30,
        max_pause_ms=None,
        keep_pause_ms=0.0,
        presence_db=2.0,
        warmth_db=2.0,
        hpf_hz=70.0,
        lpf_hz=None,
        target_dbfs=-14.5,
    ),
    "WORRIED": AudioDynamicsProfile(
        tempo=0.94,
        semitones=-0.25,
        max_pause_ms=None,
        keep_pause_ms=0.0,
        presence_db=-2.0,
        warmth_db=1.0,
        hpf_hz=60.0,
        lpf_hz=None,
        target_dbfs=-20.0,
    ),
}

# (tempo_mult, semitone_offset, presence_offset_db, warmth_offset_db, dbfs_offset, lpf_hz)
_AGE_DYNAMICS_MODIFIERS: dict[str, tuple[float, float, float, float, float, float | None]] = {
    "20S": (1.03, 0.45, 1.0, -0.5, 0.5, None),
    "30S": (1.00, 0.00, 0.0, 0.0, 0.0, None),
    "40S": (0.98, -0.45, 0.0, 1.5, 0.0, None),
    "50S+": (0.94, -0.95, -1.0, 2.5, -0.5, 5800.0),
}


def resolve_audio_dynamics(voice: str | None, age: str | None) -> AudioDynamicsProfile:
    """Resolve emotion + age acoustic dynamics clamped strictly within natural human bounds."""
    emo_key = normalize_voice_emotion(voice)
    age_key = normalize_age(age)
    base = _EMOTION_DYNAMICS[emo_key]
    t_mult, st_off, pres_off, warm_off, db_off, lpf_hz = _AGE_DYNAMICS_MODIFIERS[age_key]

    tempo = max(0.88, min(1.24, round(base.tempo * t_mult, 3)))
    semitones = max(-1.40, min(1.50, round(base.semitones + st_off, 2)))
    presence_db = max(-4.0, min(6.0, round(base.presence_db + pres_off, 2)))
    warmth_db = max(-2.0, min(4.0, round(base.warmth_db + warm_off, 2)))
    target_dbfs = max(-22.0, min(-10.5, round(base.target_dbfs + db_off, 2)))

    max_pause = base.max_pause_ms
    keep_pause = base.keep_pause_ms
    if max_pause is not None:
        # Older callers keep slightly more breathing space even in crisis.
        age_pause_scale = {"20S": 0.90, "30S": 1.00, "40S": 1.12, "50S+": 1.25}[age_key]
        max_pause = round(max_pause * age_pause_scale, 1)
        keep_pause = round(keep_pause * age_pause_scale, 1)

    return AudioDynamicsProfile(
        tempo=tempo,
        semitones=semitones,
        max_pause_ms=max_pause,
        keep_pause_ms=keep_pause,
        presence_db=presence_db,
        warmth_db=warmth_db,
        hpf_hz=base.hpf_hz,
        lpf_hz=lpf_hz,
        target_dbfs=target_dbfs,
    )


def _biquad_peaking(sr: int, f0: float, gain_db: float, q: float = 0.9) -> np.ndarray | None:
    nyquist = 0.5 * sr
    if f0 <= 20.0 or f0 >= nyquist * 0.92 or abs(gain_db) < 0.25:
        return None
    a = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * f0 / sr
    alpha = math.sin(w0) / (2.0 * q)
    cos_w0 = math.cos(w0)
    b0 = 1.0 + alpha * a
    b1 = -2.0 * cos_w0
    b2 = 1.0 - alpha * a
    a0 = 1.0 + alpha / a
    a1 = -2.0 * cos_w0
    a2 = 1.0 - alpha / a
    return np.array([[b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0]], dtype=np.float64)


def _build_eq_sos(sr: int, profile: AudioDynamicsProfile) -> np.ndarray | None:
    nyquist = 0.5 * sr
    sections: list[np.ndarray] = []
    if profile.hpf_hz > 20.0 and profile.hpf_hz < nyquist * 0.5:
        sections.append(signal.butter(2, profile.hpf_hz / nyquist, btype="highpass", output="sos"))
    if profile.lpf_hz is not None and profile.lpf_hz < nyquist * 0.85:
        sections.append(signal.butter(2, profile.lpf_hz / nyquist, btype="lowpass", output="sos"))
    pres = _biquad_peaking(sr, 2800.0, profile.presence_db, q=0.85)
    if pres is not None:
        sections.append(pres)
    warm = _biquad_peaking(sr, 230.0, profile.warmth_db, q=0.90)
    if warm is not None:
        sections.append(warm)
    if not sections:
        return None
    return np.vstack(sections)


def _compress_pauses(x: np.ndarray, sr: int, max_pause_ms: float, keep_pause_ms: float) -> np.ndarray:
    """Shorten internal dead-air pauses cleanly with 5ms crossfade seams."""
    win = max(1, int(sr * 0.01))  # 10ms analysis frames
    n_frames = len(x) // win
    if n_frames < 12:
        return x
    frames = x[: n_frames * win].reshape(n_frames, win)
    rms = np.sqrt(np.mean(frames ** 2, axis=1))
    peak = float(np.max(rms)) if len(rms) else 1.0
    thresh = max(0.006, peak * 0.055)
    is_silent = rms < thresh

    max_f = max(2, int(round(max_pause_ms / 10.0)))
    keep_f = max(2, int(round(keep_pause_ms / 10.0)))

    chunks: list[np.ndarray] = []
    i = 0
    while i < n_frames:
        if not is_silent[i]:
            j = i
            while j < n_frames and not is_silent[j]:
                j += 1
            chunks.append(x[i * win : j * win])
            i = j
        else:
            j = i
            while j < n_frames and is_silent[j]:
                j += 1
            run = j - i
            if i == 0 or j == n_frames:
                cap = min(run, 3)
                seg = x[(j - cap) * win : j * win] if i == 0 else x[i * win : (i + cap) * win]
                chunks.append(seg)
            elif run > max_f:
                head = keep_f // 2
                tail = keep_f - head
                left = x[i * win : (i + head) * win]
                right = x[(j - tail) * win : j * win]
                cf = min(len(left), len(right), int(sr * 0.005))
                if cf > 4:
                    fade = np.linspace(0.0, 1.0, cf, dtype=np.float32)
                    seam = left[-cf:] * (1.0 - fade) + right[:cf] * fade
                    chunks.append(np.concatenate([left[:-cf], seam, right[cf:]]))
                else:
                    chunks.append(np.concatenate([left, right]))
            else:
                chunks.append(x[i * win : j * win])
            i = j

    if n_frames * win < len(x):
        chunks.append(x[n_frames * win :])
    return np.concatenate(chunks) if chunks else x


def _wsola_time_stretch(x: np.ndarray, sr: int, speed: float) -> np.ndarray:
    """Artifact-free Waveform Similarity Overlap-Add (WSOLA) time-stretching."""
    if abs(speed - 1.0) < 0.015 or len(x) < int(sr * 0.08):
        return x
    win_len = int(sr * 0.024)
    if win_len % 2 == 1:
        win_len += 1
    hs = win_len // 2
    ha = max(1, int(round(hs * speed)))
    search = int(sr * 0.005)

    window = np.hanning(win_len).astype(np.float32)
    n_in = len(x)
    out_est = int(math.ceil(n_in / speed)) + win_len * 2
    y = np.zeros(out_est, dtype=np.float32)
    norm = np.zeros(out_est, dtype=np.float32)

    y[:win_len] += x[:win_len] * window
    norm[:win_len] += window

    in_pos = ha
    out_pos = hs
    prev_natural = hs
    stride = 4 if sr >= 32000 else 2

    while in_pos + win_len < n_in and out_pos + win_len < out_est:
        ref_start = min(max(0, prev_natural), n_in - win_len)
        ref_d = x[ref_start : ref_start + win_len : stride]
        lo = max(0, in_pos - search)
        hi = min(n_in - win_len, in_pos + search)
        best_pos = in_pos
        if hi > lo:
            best_corr = -1e30
            for cand in range(lo, hi + 1, stride):
                seg_d = x[cand : cand + win_len : stride]
                corr = float(np.dot(ref_d, seg_d))
                if corr > best_corr:
                    best_corr = corr
                    best_pos = cand
        frame = x[best_pos : best_pos + win_len]
        y[out_pos : out_pos + win_len] += frame * window
        norm[out_pos : out_pos + win_len] += window
        prev_natural = best_pos + hs
        in_pos += ha
        out_pos += hs

    valid = out_pos + win_len
    y = y[:valid]
    norm = norm[:valid]
    nz = norm > 1e-4
    y[nz] /= norm[nz]
    return y


def process_utterance_pcm(
    pcm_bytes: bytes,
    *,
    sample_rate: int,
    voice: str,
    age: str,
) -> bytes:
    """Apply emotion- and age-calibrated dynamics to a complete mono 16-bit LE PCM utterance."""
    usable = len(pcm_bytes) & ~1
    if usable < 512 or sample_rate < 8000:
        return pcm_bytes

    profile = resolve_audio_dynamics(voice, age)
    x = np.frombuffer(pcm_bytes[:usable], dtype=np.int16).astype(np.float32) / 32768.0

    # 1. Compress sluggish pauses for high-urgency states.
    if profile.max_pause_ms is not None:
        x = _compress_pauses(
            x,
            sample_rate,
            max_pause_ms=profile.max_pause_ms,
            keep_pause_ms=profile.keep_pause_ms,
        )

    # 2. Clean pitch + tempo shaping via WSOLA + resampling.
    pitch_ratio = 2.0 ** (profile.semitones / 12.0)
    wsola_speed = profile.tempo / pitch_ratio
    if abs(wsola_speed - 1.0) >= 0.015:
        x = _wsola_time_stretch(x, sample_rate, speed=wsola_speed)
    if abs(pitch_ratio - 1.0) >= 0.005 and len(x) > 32:
        new_len = max(2, int(round(len(x) / pitch_ratio)))
        idx = np.linspace(0.0, len(x) - 1, new_len, dtype=np.float32)
        x = np.interp(idx, np.arange(len(x), dtype=np.float32), x).astype(np.float32)

    # 3. Lombard vocal-effort & generational resonance EQ.
    sos = _build_eq_sos(sample_rate, profile)
    if sos is not None:
        x = signal.sosfilt(sos, x).astype(np.float32)

    # 4. Active-speech RMS loudness targeting + transparent soft-clip peak limiter.
    win = max(1, int(sample_rate * 0.02))
    n_frames = len(x) // win
    if n_frames > 2:
        frame_rms = np.sqrt(np.mean(x[: n_frames * win].reshape(n_frames, win) ** 2, axis=1))
        peak_rms = float(np.max(frame_rms)) if len(frame_rms) else 0.01
        voiced = frame_rms[frame_rms > max(0.008, peak_rms * 0.10)]
        active_rms = float(np.mean(voiced)) if len(voiced) else float(np.sqrt(np.mean(x ** 2)))
    else:
        active_rms = float(np.sqrt(np.mean(x ** 2)))

    if active_rms > 1e-4:
        target_rms = 10.0 ** (profile.target_dbfs / 20.0)
        gain = min(4.5, max(0.35, target_rms / active_rms))
        x = x * gain
        x = 0.95 * np.tanh(x / 0.95)

    return (np.clip(x, -1.0, 1.0) * 32767.0).astype(np.int16).tobytes()


class StreamingAudioDynamicsProcessor:
    """Zero-latency stateful PCM processor for live streaming phone calls.

    Preserves filter continuity across WebSocket chunks (zero boundary clicks), applies
    Lombard vocal-effort + age EQ, tracks active-speech loudness smoothly toward the
    emotion's target dBFS, and caps dead-air silent runs for FRANTIC/PANICKED/RUSHED.
    """

    def __init__(self, *, sample_rate: int, voice: str, age: str) -> None:
        self.sample_rate = sample_rate
        self.profile = resolve_audio_dynamics(voice, age)
        self._sos = _build_eq_sos(sample_rate, self.profile)
        self._zi = (
            np.zeros((self._sos.shape[0], 2), dtype=np.float64)
            if self._sos is not None
            else None
        )
        # Gradium raw voices average ~ -19 dBFS; seed gain smoothly at target / baseline.
        baseline_rms = 10.0 ** (-19.0 / 20.0)
        self._target_rms = 10.0 ** (self.profile.target_dbfs / 20.0)
        self._smoothed_gain = min(4.0, max(0.4, self._target_rms / baseline_rms))
        self._silent_ms = 0.0

    def process_chunk(self, pcm_bytes: bytes) -> bytes:
        usable = len(pcm_bytes) & ~1
        if usable < 2:
            return pcm_bytes

        x = np.frombuffer(pcm_bytes[:usable], dtype=np.int16).astype(np.float32) / 32768.0

        # 1. Stateful Lombard / age EQ (click-free across chunk seams).
        if self._sos is not None and self._zi is not None:
            y, self._zi = signal.sosfilt(self._sos, x, zi=self._zi)
            x = y.astype(np.float32)

        # 2. Optional dead-air suppression for high-urgency live calls.
        if self.profile.max_pause_ms is not None and len(x) >= int(self.sample_rate * 0.02):
            sub_len = max(1, int(self.sample_rate * 0.02))  # 20ms subframes
            kept: list[np.ndarray] = []
            for start in range(0, len(x), sub_len):
                seg = x[start : start + sub_len]
                seg_ms = (len(seg) / self.sample_rate) * 1000.0
                seg_rms = float(np.sqrt(np.mean(seg ** 2)))
                if seg_rms < 0.010:
                    self._silent_ms += seg_ms
                    if self._silent_ms <= self.profile.max_pause_ms:
                        kept.append(seg)
                else:
                    self._silent_ms = 0.0
                    kept.append(seg)
            if not kept:
                return b""
            x = np.concatenate(kept)

        # 3. Smooth active-speech loudness leveling + soft limiter.
        chunk_rms = float(np.sqrt(np.mean(x ** 2)))
        if chunk_rms > 0.012:
            desired_gain = min(4.2, max(0.35, self._target_rms / chunk_rms))
            self._smoothed_gain = 0.75 * self._smoothed_gain + 0.25 * desired_gain

        x = x * self._smoothed_gain
        x = 0.95 * np.tanh(x / 0.95)
        return (np.clip(x, -1.0, 1.0) * 32767.0).astype(np.int16).tobytes()

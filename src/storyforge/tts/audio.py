"""Pure-Python int16 mono WAV helpers: read, write, trim, pad, concatenate.

Trimming happens on samples so the front offset is exact and can be subtracted from every
word time (spec section 7, stage 4, step 2).
"""

from __future__ import annotations

import math
import sys
import wave
from array import array
from pathlib import Path


def to_array(data: bytes) -> array[int]:
    a = array("h")
    a.frombytes(data)
    if sys.byteorder == "big":
        a.byteswap()
    return a


def write_wav(path: Path, samples: array[int], sample_rate: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = array("h", samples)
    if sys.byteorder == "big":
        data.byteswap()
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(data.tobytes())


def read_wav(path: Path) -> tuple[array[int], int]:
    """Read a 16-bit PCM WAV; stereo is downmixed to mono."""
    with wave.open(str(path), "rb") as w:
        if w.getsampwidth() != 2:
            raise ValueError(f"{path}: only 16-bit PCM is supported")
        sr, ch = w.getframerate(), w.getnchannels()
        a = to_array(w.readframes(w.getnframes()))
    if ch == 1:
        return a, sr
    mono = array("h", (sum(a[i : i + ch]) // ch for i in range(0, len(a), ch)))
    return mono, sr


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / w.getframerate()


def float_to_int16(values: list[float] | array[float]) -> array[int]:
    return array("h", (max(-32768, min(32767, round(v * 32767))) for v in values))


def trim_silence(
    samples: array[int], sample_rate: int, threshold_db: float = -50.0, keep_ms: float = 20.0
) -> tuple[array[int], int]:
    """Trim leading and trailing silence. Returns (trimmed, samples removed from the front)."""
    thr = 32767 * 10 ** (threshold_db / 20)
    keep = int(sample_rate * keep_ms / 1000)
    n = len(samples)
    first = next((i for i in range(n) if abs(samples[i]) > thr), None)
    if first is None:
        return array("h"), 0
    last = next(i for i in range(n - 1, -1, -1) if abs(samples[i]) > thr)
    start = max(0, first - keep)
    end = min(n, last + 1 + keep)
    return samples[start:end], start


def silence(seconds: float, sample_rate: int) -> array[int]:
    return array("h", [0]) * max(0, round(seconds * sample_rate))


def resample_linear(samples: array[int], src_sr: int, dst_sr: int) -> array[int]:
    if src_sr == dst_sr or not samples:
        return array("h", samples)
    n_out = max(1, round(len(samples) * dst_sr / src_sr))
    out = array("h")
    ratio = (len(samples) - 1) / max(1, n_out - 1)
    for i in range(n_out):
        x = i * ratio
        lo = int(x)
        hi = min(lo + 1, len(samples) - 1)
        out.append(round(samples[lo] + (samples[hi] - samples[lo]) * (x - lo)))
    return out


def sine(seconds: float, sample_rate: int, freq: float = 220.0, amp: float = 0.3) -> array[int]:
    n = round(seconds * sample_rate)
    return array(
        "h", (round(amp * 32767 * math.sin(2 * math.pi * freq * i / sample_rate)) for i in range(n))
    )

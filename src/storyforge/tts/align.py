"""Word timing for engines without native timestamps (spec section 9.2).

``reconcile`` implements the proposed algorithm for ASR output: normalise display and
recognised tokens the same way, align them with ``difflib.SequenceMatcher``, give matched
tokens the recognised times, share each unmatched run between its two anchors in proportion
to character count, enforce monotonic times and a 60 ms minimum, and report the match ratio.
``proportional`` is the no-ASR fallback (character-proportional over the line duration).
"""

from __future__ import annotations

import difflib
import re
from collections.abc import Sequence

from storyforge.tts.base import SpokenWord

MIN_WORD_S = 0.06
_NUM = {
    "0": "zero",
    "1": "one",
    "2": "two",
    "3": "three",
    "4": "four",
    "5": "five",
    "6": "six",
    "7": "seven",
    "8": "eight",
    "9": "nine",
    "10": "ten",
}


def spoken_form(token: str) -> str:
    t = re.sub(r"[^\w']", "", token.lower()).replace("'", "")
    return _NUM.get(t, t)


def proportional(
    display: Sequence[str], duration_s: float, lead_s: float = 0.0
) -> list[SpokenWord]:
    weights = [max(1, len(w)) for w in display]
    total = sum(weights) or 1
    span = max(0.0, duration_s - lead_s)
    out, t = [], lead_s
    for w, k in zip(display, weights, strict=True):
        d = span * k / total
        out.append(SpokenWord(w, round(t, 4), round(t + max(d, MIN_WORD_S) * 0.95, 4)))
        t += d
    return enforce_monotonic(out, duration_s)


def enforce_monotonic(words: list[SpokenWord], duration_s: float) -> list[SpokenWord]:
    """Non-decreasing starts, ``start <= end``, nothing past ``duration_s``.

    A minimum word length is applied while there is room; near the end of the audio, words
    are squeezed rather than pushed past the duration.
    """
    out: list[SpokenWord] = []
    prev_end = 0.0
    for w in words:
        start = min(max(w.start_s, prev_end), duration_s)
        end = min(max(w.end_s, start + MIN_WORD_S), duration_s)
        rs = min(round(start, 4), duration_s)  # rounding must not cross the duration
        out.append(SpokenWord(w.text, rs, max(rs, min(round(max(end, start), 4), duration_s))))
        prev_end = max(end, start)
    return out


def reconcile(
    display: Sequence[str], recognised: Sequence[SpokenWord], duration_s: float
) -> tuple[list[SpokenWord], float]:
    """Return (timed display words, match ratio)."""
    if not display:
        return [], 1.0
    a = [spoken_form(w) for w in display]
    b = [spoken_form(w.text) for w in recognised]
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    times: list[tuple[float, float] | None] = [None] * len(display)
    matched = 0
    for block in sm.get_matching_blocks():
        for k in range(block.size):
            r = recognised[block.b + k]
            times[block.a + k] = (r.start_s, r.end_s)
            matched += 1
    i = 0
    while i < len(display):
        if times[i] is not None:
            i += 1
            continue
        j = i
        while j < len(display) and times[j] is None:
            j += 1
        prev = times[i - 1] if i > 0 else None
        nxt = times[j] if j < len(display) else None
        lo = prev[1] if prev else 0.0
        hi = nxt[0] if nxt else duration_s
        weights = [max(1, len(display[k])) for k in range(i, j)]
        total = sum(weights)
        t = lo
        for k, wgt in zip(range(i, j), weights, strict=True):
            d = (hi - lo) * wgt / total
            times[k] = (t, t + d)
            t += d
        i = j
    words = [SpokenWord(w, t[0], t[1]) for w, t in zip(display, times, strict=True) if t]
    return enforce_monotonic(words, duration_s), matched / len(display)


def whisper_words(wav_path: str, model_size: str = "small") -> list[SpokenWord]:  # pragma: no cover
    """Recognise words with faster-whisper (MIT, optional). Used only when an engine gives no
    native timings and ``tts.aligner`` is ``faster-whisper``."""
    try:
        from faster_whisper import WhisperModel  # type: ignore[import-not-found]  # noqa: PLC0415
    except ImportError as e:
        raise RuntimeError("faster-whisper is not installed: uv pip install faster-whisper") from e
    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    segments, _ = model.transcribe(wav_path, word_timestamps=True, vad_filter=False)
    out: list[SpokenWord] = []
    for seg in segments:
        for w in seg.words or []:
            out.append(SpokenWord(w.word.strip(), float(w.start), float(w.end)))
    return out

"""Small, dependency-free text measures used by the checkers.

These approximate what the spec asks of spaCy and LIWC with closed word lists, so every
number they produce is indicative. The lists live in ``principles/lexicons/`` and are
versioned with the rules that use them.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path

APOS = "\u2019"  # typographic apostrophe
WORD = re.compile(r"[A-Za-z0-9]+(?:['\u2019][A-Za-z]+)?")
SENTENCE = re.compile(r"(?<=[.!?])\s+")
CONTRACTION = re.compile(r"\b\w+['\u2019](s|re|ve|ll|d|t|m)\b", re.IGNORECASE)


def words(text: str) -> list[str]:
    return WORD.findall(text)


def lower_words(text: str) -> list[str]:
    return [w.lower().replace(APOS, "'") for w in words(text)]


def sentences(text: str) -> list[str]:
    return [s.strip() for s in SENTENCE.split(text.strip()) if s.strip()]


def norm_space(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def contains_verbatim(haystack: str, needle: str) -> bool:
    """Payoff check: the span exists in the narration, ignoring whitespace runs only."""
    return bool(needle.strip()) and norm_space(needle) in norm_space(haystack)


def syllables(word: str) -> int:
    """Heuristic English syllable count (vowel groups, silent final e)."""
    w = word.lower().strip("'" + APOS)
    if not w:
        return 0
    if w.isdigit():
        return len(w)
    groups = re.findall(r"[aeiouy]+", w)
    n = len(groups)
    if w.endswith("e") and not w.endswith(("le", "ee", "ye")) and n > 1:
        n -= 1
    return max(1, n)


def spoken_seconds(text: str, wpm: float) -> float:
    return len(words(text)) * 60.0 / wpm


def load_lexicon(path: Path) -> set[str]:
    if not path.exists():
        return set()
    out = set()
    for raw in path.read_text("utf-8").splitlines():
        entry = raw.split("#", 1)[0].strip().lower()
        if entry:
            out.add(entry)
    return out


def rate(tokens: list[str], vocab: Iterable[str]) -> float:
    v = set(vocab)
    return sum(1 for t in tokens if t in v) / len(tokens) if tokens else 0.0


def segments(tokens: list[str], n: int) -> list[list[str]]:
    """Split tokens into ``n`` near-equal consecutive segments."""
    n = max(1, min(n, len(tokens))) if tokens else 1
    size, extra = divmod(len(tokens), n)
    out, i = [], 0
    for k in range(n):
        j = i + size + (1 if k < extra else 0)
        out.append(tokens[i:j])
        i = j
    return out


def slope(values: list[float]) -> float:
    n = len(values)
    if n < 2:
        return 0.0
    xs = range(n)
    mx, my = (n - 1) / 2, sum(values) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, values, strict=True))
    den = sum((x - mx) ** 2 for x in xs)
    return num / den if den else 0.0


def pearson(a: list[float], b: list[float]) -> float:
    n = len(a)
    if n != len(b) or n < 2:
        return 0.0
    ma, mb = sum(a) / n, sum(b) / n
    cov = sum((x - ma) * (y - mb) for x, y in zip(a, b, strict=True))
    va = sum((x - ma) ** 2 for x in a) ** 0.5
    vb = sum((y - mb) ** 2 for y in b) ** 0.5
    return cov / (va * vb) if va and vb else 0.0


def zscore(values: list[float]) -> list[float]:
    n = len(values)
    if n == 0:
        return []
    m = sum(values) / n
    sd = (sum((v - m) ** 2 for v in values) / n) ** 0.5
    return [(v - m) / sd if sd else 0.0 for v in values]


def proper_nouns(text: str) -> set[str]:
    """Capitalised words not at a sentence start, plus numbers: a cheap NER stand-in."""
    found: set[str] = set()
    for s in sentences(text):
        ws = words(s)
        for i, w in enumerate(ws):
            if w.isdigit() or (i > 0 and w[:1].isupper() and w.lower() not in {"i", "i'm"}):
                found.add(w.lower())
    return found


def resample(points: list[float], n: int) -> list[float]:
    """Linear interpolation of a control-point shape to ``n`` evenly spaced samples."""
    if n <= 0:
        return []
    if len(points) == 1 or n == 1:
        return [points[0]] * n
    out = []
    for i in range(n):
        x = i * (len(points) - 1) / (n - 1)
        lo = int(x)
        hi = min(lo + 1, len(points) - 1)
        out.append(points[lo] + (points[hi] - points[lo]) * (x - lo))
    return out

"""Novelty and pool diversity (spec section 7, stage 1 scores).

The research names no embedding model, so the default embedder is a deterministic hashed
bag of words and bigrams: cheap, reproducible, and good enough to catch near-duplicates.
It is a placeholder to calibrate against human ratings; swap in a real embedding model
through the :class:`Embedder` protocol. Embedding distance rewards nonsense, so novelty
never passes an idea without the usefulness judge.
"""

from __future__ import annotations

import hashlib
import itertools
import math
from collections.abc import Sequence
from typing import Protocol

from storyforge.principles.text import lower_words

STOP = {
    "the",
    "a",
    "an",
    "and",
    "or",
    "of",
    "to",
    "in",
    "on",
    "is",
    "are",
    "it",
    "that",
    "this",
    "for",
    "with",
    "as",
    "at",
    "by",
    "be",
    "was",
    "were",
    "you",
    "your",
    "its",
    "from",
}


class Embedder(Protocol):
    name: str

    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


class HashingEmbedder:
    name = "hashing-bow-512"

    def __init__(self, dims: int = 512) -> None:
        self.dims = dims

    def _vec(self, text: str) -> list[float]:
        toks = [t for t in lower_words(text) if t not in STOP]
        feats = toks + [f"{a}_{b}" for a, b in itertools.pairwise(toks)]
        v = [0.0] * self.dims
        for f in feats:
            h = int.from_bytes(hashlib.blake2b(f.encode(), digest_size=8).digest(), "big")
            v[h % self.dims] += 1.0 if (h >> 63) & 1 else -1.0
        norm = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / norm for x in v]

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def novelty(idea: Sequence[float], references: Sequence[Sequence[float]]) -> float:
    """1 minus the maximum cosine similarity to any reference (archive + default idea)."""
    if not references:
        return 1.0
    return 1.0 - max(cosine(idea, r) for r in references)


def pairwise_distances(vectors: Sequence[Sequence[float]]) -> list[float]:
    return [
        1.0 - cosine(vectors[i], vectors[j])
        for i in range(len(vectors))
        for j in range(i + 1, len(vectors))
    ]


def near_duplicates(vectors: Sequence[Sequence[float]], min_distance: float) -> list[int]:
    """Indices to drop so that no two kept vectors are closer than ``min_distance``."""
    dropped: list[int] = []
    for i in range(len(vectors)):
        if i in dropped:
            continue
        for j in range(i + 1, len(vectors)):
            if j not in dropped and 1.0 - cosine(vectors[i], vectors[j]) < min_distance:
                dropped.append(j)
    return sorted(dropped)


def dat_score(nouns: Sequence[str], embedder: Embedder) -> float:
    """DAT-style spread: mean pairwise distance of up to 7 salient words, times 100."""
    picked = list(dict.fromkeys(nouns))[:7]
    if len(picked) < 2:
        return 0.0
    d = pairwise_distances(embedder.embed(picked))
    return round(100 * sum(d) / len(d), 2)

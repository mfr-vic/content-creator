"""Emotional-arc matching (spec section 8, Reagan et al.).

Per-beat valence is mean-centred and correlated with six template shapes; the best match
labels the arc. No Fourier smoothing (``emo.no_fourier``): it assumes periodicity.
"""

from __future__ import annotations

from collections.abc import Mapping

from storyforge.principles import text as tx
from storyforge.principles.library import Arc


def classify_arc(valence: list[float], arcs: Mapping[str, Arc]) -> tuple[str, float, float]:
    """Return (best arc id, its correlation, margin over the second best)."""
    if not arcs or len(valence) < 2:
        return ("unknown", 0.0, 0.0)
    m = sum(valence) / len(valence)
    centred = [v - m for v in valence]
    scored = sorted(
        ((tx.pearson(centred, tx.resample(a.shape, len(valence))), a.id) for a in arcs.values()),
        reverse=True,
    )
    best_r, best_id = scored[0]
    second = scored[1][0] if len(scored) > 1 else -1.0
    return best_id, best_r, best_r - second


def moving_average(values: list[float], k: int = 2) -> list[float]:
    if k <= 1 or len(values) < k:
        return list(values)
    return [sum(values[i : i + k]) / k for i in range(len(values) - k + 1)]

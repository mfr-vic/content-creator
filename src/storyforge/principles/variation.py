"""Variation budget: reuse caps over a rolling window of past runs (spec section 7, stage 1).

Guards against the templated, mass-produced pattern that YouTube, TikTok and Instagram
rules describe. Over-budget options are removed before selection, and the window state is
recorded as a Decision.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable, Sequence
from pathlib import Path

from storyforge.models.creative import Chosen
from storyforge.models.manifest import Manifest

DIMENSIONS = ("style", "arc", "template", "hook_archetype")


def window_choices(history: Sequence[Manifest], runs_dir: Path, window: int) -> list[Chosen]:
    out: list[Chosen] = []
    for m in history:
        if len(out) >= window:
            break
        p = runs_dir / m.run_id / "01_ideate" / "chosen.json"
        if p.exists():
            try:
                out.append(Chosen.model_validate(json.loads(p.read_text("utf-8"))))
            except ValueError:
                continue
    return out


def usage(chosen: Iterable[Chosen]) -> dict[str, Counter[str]]:
    c: dict[str, Counter[str]] = {d: Counter() for d in DIMENSIONS}
    for ch in chosen:
        c["style"][ch.style_card] += 1
        c["arc"][ch.arc] += 1
        c["template"][ch.template] += 1
        c["hook_archetype"][ch.idea.hook_archetype or "unknown"] += 1
    return c


def allowed(
    options: Sequence[str], dimension: str, counts: dict[str, Counter[str]], caps: dict[str, int]
) -> list[str]:
    cap = caps.get(dimension)
    if cap is None:
        return list(options)
    ok = [o for o in options if counts[dimension][o] < cap]
    return ok


def least_used(options: Sequence[str], dimension: str, counts: dict[str, Counter[str]]) -> str:
    """Deterministic pick: fewest uses in the window, ties broken by declared order."""
    return min(options, key=lambda o: (counts[dimension][o], list(options).index(o)))

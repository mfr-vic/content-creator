"""Parsers for ffmpeg's loudnorm JSON and ebur128 summary (spec section 10)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

JSON_BLOCK = re.compile(r"\{[^{}]*\"input_i\"[^{}]*\}", re.DOTALL)


def parse_loudnorm_json(log_text: str) -> dict[str, str]:
    """Return the last loudnorm JSON block printed in a log."""
    blocks = JSON_BLOCK.findall(log_text)
    if not blocks:
        raise ValueError("no loudnorm JSON summary found in ffmpeg output")
    data: dict[str, str] = json.loads(blocks[-1])
    return data


@dataclass(frozen=True)
class Ebur128Summary:
    integrated_lufs: float
    lra: float | None
    true_peak_dbfs: float | None


def parse_ebur128_summary(log_text: str) -> Ebur128Summary:
    idx = log_text.rfind("Summary:")
    if idx < 0:
        raise ValueError("no ebur128 summary found in ffmpeg output")
    tail = log_text[idx:]
    i = re.search(r"I:\s*(-?[\d.]+|-inf)\s*LUFS", tail)
    if not i:
        raise ValueError("ebur128 summary has no integrated loudness")
    lra = re.search(r"LRA:\s*(-?[\d.]+)\s*LU\b", tail)
    peak = re.search(r"True peak:\s*\n?\s*Peak:\s*(-?[\d.]+|-inf)\s*dBFS", tail)
    return Ebur128Summary(
        integrated_lufs=float(i.group(1)),
        lra=float(lra.group(1)) if lra else None,
        true_peak_dbfs=float(peak.group(1)) if peak else None,
    )

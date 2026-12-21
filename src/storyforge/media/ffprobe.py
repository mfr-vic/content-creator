"""ffprobe wrappers and the post-condition every produced clip must pass."""

from __future__ import annotations

import json
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any

from storyforge.proc.run import capture


def probe(path: Path) -> dict[str, Any]:
    out = capture(
        [
            "ffprobe",
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ],
        timeout_s=60,
    )
    data: dict[str, Any] = json.loads(out)
    return data


@dataclass(frozen=True)
class MediaInfo:
    duration: float
    width: int | None
    height: int | None
    fps: Fraction | None
    vcodec: str | None
    pix_fmt: str | None
    acodec: str | None
    audio_streams: int
    sample_rate: int | None


def info(data: dict[str, Any]) -> MediaInfo:
    streams = data.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = [s for s in streams if s.get("codec_type") == "audio"]
    fps = None
    if v and v.get("avg_frame_rate") not in (None, "0/0"):
        fps = Fraction(v["avg_frame_rate"])
    dur = float(data.get("format", {}).get("duration") or (v or {}).get("duration") or 0)
    return MediaInfo(
        duration=dur,
        width=v.get("width") if v else None,
        height=v.get("height") if v else None,
        fps=fps,
        vcodec=v.get("codec_name") if v else None,
        pix_fmt=v.get("pix_fmt") if v else None,
        acodec=audio[0].get("codec_name") if audio else None,
        audio_streams=len(audio),
        sample_rate=int(audio[0]["sample_rate"]) if audio and audio[0].get("sample_rate") else None,
    )


class PostConditionError(RuntimeError):
    pass


def check_clip(
    mi: MediaInfo,
    *,
    width: int | None = None,
    height: int | None = None,
    fps: int | None = None,
    duration: float | None = None,
    tol: float = 0.1,
    vcodec: str | None = None,
    pix_fmt: str | None = None,
    acodec: str | None = None,
    audio_streams: int | None = None,
) -> list[str]:
    """Return a list of problems (empty when the clip passes)."""
    p = []
    if width is not None and (mi.width, mi.height) != (width, height):
        p.append(f"size {mi.width}x{mi.height}, want {width}x{height}")
    if fps is not None and mi.fps != Fraction(fps):
        p.append(f"fps {mi.fps}, want {fps}")
    if duration is not None and abs(mi.duration - duration) > tol:
        p.append(f"duration {mi.duration:.3f}s, want {duration:.3f}±{tol}s")
    if vcodec is not None and mi.vcodec != vcodec:
        p.append(f"video codec {mi.vcodec}, want {vcodec}")
    if pix_fmt is not None and mi.pix_fmt != pix_fmt:
        p.append(f"pixel format {mi.pix_fmt}, want {pix_fmt}")
    if acodec is not None and mi.acodec != acodec:
        p.append(f"audio codec {mi.acodec}, want {acodec}")
    if audio_streams is not None and mi.audio_streams != audio_streams:
        p.append(f"{mi.audio_streams} audio streams, want {audio_streams}")
    return p

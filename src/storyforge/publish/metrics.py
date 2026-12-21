"""Analytics read-back (spec 11): one ``metrics.jsonl`` record per video, platform and pull.

Only the YouTube retention pull is automated; TikTok's Display API has counts only and
Instagram insights need a Business account, so those records are entered by hand.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from storyforge.models.manifest import Manifest
from storyforge.proc.atomic import atomic_write_text

FIELDS = [
    "video_id",
    "platform",
    "platform_video_id",
    "pulled_at",
    "age_hours",
    "views",
    "likes",
    "comments",
    "shares",
    "saves",
    "avg_view_duration_s",
    "avg_view_pct",
    "skip_rate_3s",
    "retention_curve",
]


def creative_variables(run_root: Path, manifest: Manifest) -> dict[str, Any]:
    out: dict[str, Any] = {"duration_s": manifest.totals.output_duration_s}
    chosen = run_root / "01_ideate" / "chosen.json"
    if chosen.exists():
        c = json.loads(chosen.read_text("utf-8"))
        out |= {
            "template": c.get("template"),
            "arc": c.get("arc"),
            "style_card": c.get("style_card"),
            "tension_mode": c.get("tension_mode"),
            "hook_type": (c.get("idea") or {}).get("hook_archetype"),
        }
    snap = run_root / "config.snapshot.yaml"
    if snap.exists():
        import yaml  # noqa: PLC0415

        cfg = yaml.safe_load(snap.read_text("utf-8")) or {}
        out["caption_mode"] = (cfg.get("captions") or {}).get("mode")
        out["voice"] = (cfg.get("tts") or {}).get("voice")
    return out


def record(
    run_root: Path,
    manifest: Manifest,
    platform: str,
    platform_video_id: str | None,
    published_at: datetime | None,
    values: dict[str, Any],
) -> dict[str, Any]:
    now = datetime.now(UTC)
    age = round((now - published_at).total_seconds() / 3600, 1) if published_at else None
    rec = dict.fromkeys(FIELDS)
    rec |= {
        "video_id": manifest.run_id,
        "platform": platform,
        "platform_video_id": platform_video_id,
        "pulled_at": now.isoformat(timespec="seconds"),
        "age_hours": age,
    }
    rec |= {k: v for k, v in values.items() if k in FIELDS}
    rec["creative"] = creative_variables(run_root, manifest)
    return rec


def append(path: Path, rec: dict[str, Any]) -> None:
    old = path.read_text("utf-8") if path.exists() else ""
    atomic_write_text(path, old + json.dumps(rec, ensure_ascii=False) + "\n")


def youtube_retention(
    creds: Any, video_id: str, start: str, end: str
) -> dict[str, Any]:  # pragma: no cover
    """Audience retention for one video (scope ``yt-analytics.readonly``, from memory)."""
    from googleapiclient.discovery import build  # noqa: PLC0415

    yta = build("youtubeAnalytics", "v2", credentials=creds, cache_discovery=False)
    res = (
        yta.reports()
        .query(
            ids="channel==MINE",
            startDate=start,
            endDate=end,
            dimensions="elapsedVideoTimeRatio",
            metrics="audienceWatchRatio,relativeRetentionPerformance",
            filters=f"video=={video_id}",
        )
        .execute()
    )
    rows = res.get("rows", [])
    curve = [[r[0], r[1]] for r in rows]
    hook = curve[0][1] if curve else None
    return {
        "retention_curve": curve,
        "avg_view_pct": None,
        "skip_rate_3s": None,
        "hook_watch_ratio": hook,
    }

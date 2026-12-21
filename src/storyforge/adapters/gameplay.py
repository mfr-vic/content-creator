"""Free-to-use gameplay clips from a local folder (spec 9.6a).

Each clip needs a sidecar ``<clip>.licence.yaml`` with ``source_url``, ``uploader_terms`` and
``checked_on``; clips without one are skipped. The component is non-commercial in the registry
until the uploader's terms and the game publisher's rules have been read per clip. A window
offset is chosen per shot from the run id (random but logged and reproducible).
"""

from __future__ import annotations

import hashlib
import shutil
from typing import TYPE_CHECKING

import yaml

from storyforge.adapters.base import Fetched, RouteUnavailableError, ShotRequest
from storyforge.pipeline.hashing import sha256_file

if TYPE_CHECKING:
    from storyforge.pipeline.context import StageContext

EXTS = {".mp4", ".mov", ".mkv", ".webm"}


class GameplayRoute:
    name = "gameplay"

    def available(self, ctx: StageContext) -> str | None:
        d = ctx.settings.visuals.gameplay_dir
        if d is None or not d.is_dir():
            return "visuals.gameplay_dir is not set"
        return None

    def fetch(self, ctx: StageContext, req: ShotRequest) -> Fetched:
        d = ctx.settings.visuals.gameplay_dir
        if d is None:
            raise RouteUnavailableError("visuals.gameplay_dir is not set")
        clips = sorted(
            p
            for p in d.iterdir()
            if p.suffix.lower() in EXTS and p.with_suffix(".licence.yaml").exists()
        )
        if not clips:
            raise RouteUnavailableError(f"no clip with a .licence.yaml sidecar in {d}")
        seed = int(hashlib.sha256(f"{ctx.manifest.run_id}:{req.shot_id}".encode()).hexdigest(), 16)
        src = clips[seed % len(clips)]
        dur = float(ctx.probe(src).get("format", {}).get("duration") or 0)
        if dur < req.duration_s:
            raise RouteUnavailableError(f"{src.name} is shorter than the shot")
        span = max(0.0, dur - req.duration_s - 1.0)
        offset = round((seed >> 32) % 10_000 / 10_000 * span, 2)
        dest = ctx.out(f"assets/gameplay-{src.name}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists():
            shutil.copyfile(src, dest)
        meta = yaml.safe_load(src.with_suffix(".licence.yaml").read_text("utf-8")) or {}
        credit = {
            "asset_id": f"gameplay-{src.stem}",
            "kind": "video",
            "provider": "gameplay-clips",
            "source_page_url": meta.get("source_url"),
            "sha256": sha256_file(dest),
            "license_name": "uploader-label",
            "license_note": meta.get("uploader_terms"),
            "license_checked_at": meta.get("checked_on"),
            "commercial_use": False,
            "in_s": offset,
            "out_s": round(offset + req.duration_s, 3),
        }
        return Fetched(
            kind="gameplay",
            component="gameplay-clips",
            local_path=dest,
            source_in_s=offset,
            credit=credit,
        )

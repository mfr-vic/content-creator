"""Stock footage and photos from Pexels and Pixabay (spec 9.7).

Rules: cache every search for ``visuals.search_cache_hours``; download only the file used;
cache downloads by URL hash in the cross-run cache; store the provider's licence name per
asset. Pexels filters portrait server-side; Pixabay is filtered client-side and is the second
choice because its API forbids systematic mass downloads.
"""

from __future__ import annotations

import json
import shutil
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

import httpx
import platformdirs

from storyforge.adapters.base import Fetched, RouteUnavailableError, ShotKind, ShotRequest
from storyforge.pipeline.hashing import sha256_file, sha256_text
from storyforge.proc.atomic import atomic_write_text

if TYPE_CHECKING:
    from storyforge.pipeline.context import StageContext

TIMEOUT = httpx.Timeout(30.0, connect=10.0)
LICENCES = {
    "pexels": ("Pexels License", "https://www.pexels.com/license/"),
    "pixabay": ("Pixabay Content License", "https://pixabay.com/service/license-summary/"),
}


@dataclass(frozen=True)
class Candidate:
    provider: str
    asset_id: str
    kind: str  # video | photo
    page_url: str
    download_url: str
    width: int
    height: int
    duration_s: float | None
    creator_name: str
    creator_url: str | None


def _cache_dir(ctx: StageContext, sub: str) -> Path:
    base = ctx.settings.cas_dir or Path(platformdirs.user_cache_dir("storyforge"))
    d = base / sub
    d.mkdir(parents=True, exist_ok=True)
    return d


def _cached_get(
    ctx: StageContext, url: str, params: dict[str, Any], headers: dict[str, str]
) -> dict[str, Any]:
    """GET JSON with a 24-hour search cache. The key excludes secrets (headers, ``key``)."""
    public = {k: v for k, v in sorted(params.items()) if k != "key"}
    key = sha256_text(url + json.dumps(public, sort_keys=True))
    path = _cache_dir(ctx, "stock-search") / f"{key}.json"
    max_age = ctx.settings.visuals.search_cache_hours * 3600
    if path.exists() and time.time() - path.stat().st_mtime < max_age:
        data: dict[str, Any] = json.loads(path.read_text("utf-8"))
        return data
    with httpx.Client(timeout=TIMEOUT, follow_redirects=True) as client:
        r = client.get(url, params=params, headers=headers)
    if r.status_code == 429:
        raise RouteUnavailableError(f"{url}: rate limited")
    r.raise_for_status()
    fresh: dict[str, Any] = r.json()
    atomic_write_text(path, json.dumps(fresh))
    return fresh


def pexels_search(ctx: StageContext, query: str, kind: str) -> list[Candidate]:
    key = ctx.settings.pexels_api_key
    if key is None:
        raise RouteUnavailableError("PEXELS_API_KEY is not set")
    headers = {"Authorization": key.get_secret_value()}
    if kind == "video":
        data = _cached_get(
            ctx,
            "https://api.pexels.com/v1/videos/search",
            {"query": query, "orientation": "portrait", "per_page": 15},
            headers,
        )
        out = []
        for v in data.get("videos", []):
            files = [
                f
                for f in v.get("video_files", [])
                if f.get("file_type") == "video/mp4"
                and f.get("height")
                and f["height"] > (f.get("width") or 0)
            ]
            if not files:
                continue
            # the smallest file that still covers 1080 wide, else the largest
            big = [f for f in files if (f.get("width") or 0) >= 1080]
            f = min(big, key=lambda x: x["width"]) if big else max(files, key=lambda x: x["width"])
            user = v.get("user") or {}
            out.append(
                Candidate(
                    "pexels",
                    str(v["id"]),
                    "video",
                    v.get("url", ""),
                    f["link"],
                    f["width"],
                    f["height"],
                    float(v.get("duration") or 0),
                    user.get("name", "unknown"),
                    user.get("url"),
                )
            )
        return out
    data = _cached_get(
        ctx,
        "https://api.pexels.com/v1/search",
        {"query": query, "orientation": "portrait", "per_page": 15},
        headers,
    )
    return [
        Candidate(
            "pexels",
            str(p["id"]),
            "photo",
            p.get("url", ""),
            p["src"].get("large2x") or p["src"]["original"],
            int(p.get("width") or 0),
            int(p.get("height") or 0),
            None,
            p.get("photographer", "unknown"),
            p.get("photographer_url"),
        )
        for p in data.get("photos", [])
        if p.get("src")
    ]


def pixabay_search(ctx: StageContext, query: str, kind: str) -> list[Candidate]:
    key = ctx.settings.pixabay_api_key
    if key is None:
        raise RouteUnavailableError("PIXABAY_API_KEY is not set")
    k = key.get_secret_value()
    if kind == "video":
        data = _cached_get(
            ctx,
            "https://pixabay.com/api/videos/",
            {"key": k, "q": query, "per_page": 20, "safesearch": "true"},
            {},
        )
        out = []
        for h in data.get("hits", []):
            vids = [
                v
                for v in (h.get("videos") or {}).values()
                if v.get("url") and (v.get("height") or 0) > (v.get("width") or 0)
            ]
            if not vids:
                continue  # Pixabay has no portrait filter; keep portrait files only
            v = max(vids, key=lambda x: x.get("width") or 0)
            out.append(
                Candidate(
                    "pixabay",
                    str(h["id"]),
                    "video",
                    h.get("pageURL", ""),
                    v["url"],
                    v["width"],
                    v["height"],
                    float(h.get("duration") or 0),
                    h.get("user", "unknown"),
                    None,
                )
            )
        return out
    data = _cached_get(
        ctx,
        "https://pixabay.com/api/",
        {
            "key": k,
            "q": query,
            "per_page": 20,
            "image_type": "photo",
            "orientation": "vertical",
            "safesearch": "true",
        },
        {},
    )
    return [
        Candidate(
            "pixabay",
            str(h["id"]),
            "photo",
            h.get("pageURL", ""),
            h["largeImageURL"],
            int(h.get("imageWidth") or 0),
            int(h.get("imageHeight") or 0),
            None,
            h.get("user", "unknown"),
            None,
        )
        for h in data.get("hits", [])
        if h.get("largeImageURL")
    ]


SEARCH = {"pexels": pexels_search, "pixabay": pixabay_search}


def download(ctx: StageContext, url: str, suffix: str) -> Path:
    """Download into the cross-run cache (by URL hash), with a size cap."""
    cap = ctx.settings.visuals.max_download_mb * 1024 * 1024
    path = _cache_dir(ctx, "stock-files") / f"{sha256_text(url)[:32]}{suffix}"
    if path.exists():
        return path
    tmp = path.with_suffix(path.suffix + ".part")
    size = 0
    with (
        httpx.Client(timeout=TIMEOUT, follow_redirects=True) as client,
        client.stream("GET", url) as r,
    ):
        r.raise_for_status()
        with tmp.open("wb") as fh:
            for chunk in r.iter_bytes(1 << 16):
                size += len(chunk)
                if size > cap:
                    fh.close()
                    tmp.unlink(missing_ok=True)
                    raise RouteUnavailableError(f"download over {cap >> 20} MB: {url}")
                fh.write(chunk)
    tmp.replace(path)
    return path


class StockRoute:
    """``stock_video`` or ``stock_photo`` over the configured providers in order."""

    def __init__(self, kind: str) -> None:
        self.kind = kind  # video | photo
        self.name = f"stock_{kind}"

    def providers(self, ctx: StageContext) -> list[str]:
        v = ctx.settings.visuals
        return v.stock_video_providers if self.kind == "video" else v.stock_photo_providers

    def available(self, ctx: StageContext) -> str | None:
        s = ctx.settings
        keys = {"pexels": s.pexels_api_key, "pixabay": s.pixabay_api_key}
        if not any(keys.get(p) is not None for p in self.providers(ctx)):
            return "no stock provider API key is set"
        return None

    def fetch(self, ctx: StageContext, req: ShotRequest) -> Fetched:
        used: set[str] = ctx.extra.setdefault("stock_used", set())
        reasons = []
        for provider in self.providers(ctx):
            search = SEARCH.get(provider)
            if search is None:
                reasons.append(f"{provider}: no adapter")
                continue
            try:
                cands = search(ctx, req.query, self.kind)
            except (RouteUnavailableError, httpx.HTTPError) as e:
                reasons.append(f"{provider}: {e}")
                continue
            for c in cands:
                uid = f"{c.provider}:{c.asset_id}"
                if uid in used:
                    continue  # no repeated clip inside one video
                if c.kind == "video" and (c.duration_s or 0) < req.duration_s:
                    continue
                return self._take(ctx, req, c, uid, used)
            reasons.append(f"{provider}: no usable result for {req.query!r}")
        raise RouteUnavailableError("; ".join(reasons))

    def _take(
        self, ctx: StageContext, req: ShotRequest, c: Candidate, uid: str, used: set[str]
    ) -> Fetched:
        suffix = (
            ".mp4" if c.kind == "video" else Path(c.download_url.split("?")[0]).suffix or ".jpg"
        )
        cached = download(ctx, c.download_url, suffix)
        dest = ctx.out(f"assets/{c.provider}-{c.kind}-{c.asset_id}{suffix}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(cached, dest)
        used.add(uid)
        lic_name, lic_url = LICENCES[c.provider]
        now = datetime.now(UTC)
        credit = {
            "asset_id": f"{c.provider}-{c.kind}-{c.asset_id}",
            "kind": c.kind,
            "provider": c.provider,
            "provider_asset_id": c.asset_id,
            "source_page_url": c.page_url,
            "download_url": c.download_url,
            "sha256": sha256_file(dest),
            "creator_name": c.creator_name,
            "creator_url": c.creator_url,
            "license_name": lic_name,
            "license_url": lic_url,
            "license_checked_at": "2026-12-21",
            "attribution_required": False,
            "attribution_text": f"{'Video' if c.kind == 'video' else 'Photo'} by "
            f"{c.creator_name} on {c.provider.title()}",
            "ai_generated": False,
            "search_query": req.query,
            "retrieved_at": now.isoformat(timespec="seconds"),
        }
        kind: ShotKind = "stock_video" if c.kind == "video" else "stock_image"
        return Fetched(kind=kind, component=c.provider, local_path=dest, credit=credit)

"""Instagram Reels: a manual checklist (spec 11). The Graph API has no AI-disclosure field, so
the "AI info" label must be added in the app; posting by hand is the default."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from storyforge.publish.base import PublishResult
from storyforge.publish.disclosure import caption_problems


def checklist(video: Path, caption: str, disclosure: dict[str, Any]) -> str:
    return "\n".join(
        [
            "# Instagram Reels: manual post",
            "",
            f"- [ ] Upload `{video.name}` as a Reel from a Business or Creator account.",
            "- [ ] Paste the caption below (max 2,200 characters, 30 hashtags).",
            f"- [ ] {disclosure['platforms']['instagram']['step']}"
            + (" (required: synthetic media)" if disclosure["contains_synthetic_media"] else ""),
            "- [ ] Keep the cover frame free of text outside the safe zone.",
            "",
            "## Caption",
            "",
            caption,
            "",
        ]
    )


class InstagramPublisher:
    platform = "instagram"

    def prepare(self, video: Path, meta: dict[str, Any], disclosure: dict[str, Any]) -> list[str]:
        return caption_problems("instagram", meta["caption"])

    def upload(
        self, video: Path, meta: dict[str, Any], disclosure: dict[str, Any]
    ) -> PublishResult:
        return PublishResult("instagram", "manual", sent={"caption": meta["caption"]})

    def status(self, platform_video_id: str) -> dict[str, Any]:
        return {}

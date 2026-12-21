"""TikTok: a manual checklist (spec 11). Unaudited Direct Post forces private posts on a
private account, and the audit guidelines reject tools that post to your own accounts, so the
default is that a person uploads the approved file in the app."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from storyforge.publish.base import PublishResult
from storyforge.publish.disclosure import caption_problems


def checklist(video: Path, caption: str, disclosure: dict[str, Any]) -> str:
    return "\n".join(
        [
            "# TikTok: manual post",
            "",
            f"- [ ] Upload `{video.name}` in the TikTok app (do not re-encode or add a watermark).",
            "- [ ] Paste the caption below.",
            f"- [ ] {disclosure['platforms']['tiktok']['step']}"
            + (" (required: synthetic media)" if disclosure["contains_synthetic_media"] else ""),
            "- [ ] Check that no tool watermark, logo or link is visible.",
            "- [ ] After posting, record the video id with `storyforge metrics` if you track it.",
            "",
            "## Caption",
            "",
            caption,
            "",
        ]
    )


class TikTokPublisher:
    platform = "tiktok"

    def prepare(self, video: Path, meta: dict[str, Any], disclosure: dict[str, Any]) -> list[str]:
        return caption_problems("tiktok", meta["caption"])

    def upload(
        self, video: Path, meta: dict[str, Any], disclosure: dict[str, Any]
    ) -> PublishResult:
        return PublishResult("tiktok", "manual", sent={"caption": meta["caption"]})

    def status(self, platform_video_id: str) -> dict[str, Any]:
        return {}

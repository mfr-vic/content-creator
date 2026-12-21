"""AI-disclosure record and per-platform metadata limits (spec section 11).

Default (proposed): the disclosure flag is true whenever a synthetic voice or a generative
visual is used. YouTube takes ``status.containsSyntheticMedia`` by API; TikTok's ``is_aigc``
exists only on audited Direct Post, so it is a manual step here; Instagram has no API field.
"""

from __future__ import annotations

import re
from typing import Any

from storyforge.models.common import Shot
from storyforge.settings import Settings

LIMITS = {
    "youtube": {"title": 100, "description": 5000, "tags_total": 500},
    "tiktok": {"caption": 2200},
    "instagram": {"caption": 2200, "hashtags": 30},
}
URL = re.compile(r"https?://|www\.|\.(com|net|org|io)\b", re.IGNORECASE)


def disclosure(settings: Settings, shots: list[Shot]) -> dict[str, Any]:
    tts = settings.tts
    generative = sorted(
        {s.generator or s.kind for s in shots if s.kind in ("agent_render", "collage")}
    )
    synthetic_voice = True  # every engine Storyforge drives produces synthetic speech
    flag = settings.publish.disclosure_default or synthetic_voice or bool(generative)
    vs = tts.voicestudio
    return {
        "ai_voice": synthetic_voice,
        "voice_source": f"{tts.engine}:{vs.voice if tts.engine == 'voicestudio' else tts.voice}",
        "cloned_from": vs.voice if tts.engine == "voicestudio" and vs.clone else None,
        "consent_ref": vs.consent_ref if tts.engine == "voicestudio" and vs.clone else None,
        "generative_visuals": generative,
        "contains_synthetic_media": flag,
        "platforms": {
            "youtube": {"how": "api", "field": "status.containsSyntheticMedia", "value": flag},
            "tiktok": {
                "how": "manual",
                "step": "Turn on 'AI-generated content' in the post settings",
            },
            "instagram": {"how": "manual", "step": "Add the 'AI info' label before sharing"},
        },
    }


def youtube_metadata(
    title: str, description: str, tags: list[str]
) -> tuple[dict[str, Any], list[str]]:
    lim = LIMITS["youtube"]
    problems = []
    if len(title) > lim["title"]:
        problems.append(f"title is {len(title)} characters (max {lim['title']})")
    if len(description) > lim["description"]:
        problems.append(f"description is {len(description)} characters")
    kept: list[str] = []
    total = 0
    for t in tags:
        cost = len(t) + (2 if " " in t else 0) + (1 if kept else 0)
        if total + cost > lim["tags_total"]:
            break
        kept.append(t)
        total += cost
    return {"title": title, "description": description, "tags": kept}, problems


def caption_problems(platform: str, caption: str) -> list[str]:
    lim = LIMITS[platform]
    problems = []
    units = len(caption.encode("utf-16-le")) // 2
    if units > lim["caption"]:
        problems.append(f"{platform} caption is {units} UTF-16 units (max {lim['caption']})")
    if platform == "instagram" and caption.count("#") > lim["hashtags"]:
        problems.append("more than 30 hashtags")
    return problems


def burned_text_problems(texts: list[str]) -> list[str]:
    """TikTok: no watermark, logo or link added by the posting tool may be burned in."""
    return [f"burned-in text looks like a URL: {t!r}" for t in texts if URL.search(t)]

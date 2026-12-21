from pathlib import Path

from storyforge.models.common import Shot
from storyforge.publish.disclosure import (
    burned_text_problems,
    caption_problems,
    disclosure,
    youtube_metadata,
)
from storyforge.publish.youtube import request_body
from storyforge.settings import load_settings


def test_disclosure_defaults_to_true_for_synthetic_voice() -> None:
    s = load_settings(Path("tests/fixtures/config_smoke.yaml"))
    d = disclosure(s, [Shot(id="S1", line_ids=["L1"], kind="test", start_s=0, end_s=1)])
    assert d["contains_synthetic_media"] is True
    assert d["platforms"]["youtube"]["how"] == "api"
    assert d["platforms"]["instagram"]["how"] == "manual"


def test_youtube_body_always_sets_privacy() -> None:
    body = request_body(
        {"title": "t", "description": "d", "tags": []},
        privacy="private",
        category_id="22",
        synthetic=True,
    )
    assert body["status"]["privacyStatus"] == "private"
    assert body["status"]["containsSyntheticMedia"] is True


def test_metadata_limits() -> None:
    meta, problems = youtube_metadata("x" * 101, "d", ["tag"] * 200)
    assert problems and sum(len(t) + 1 for t in meta["tags"]) <= 501
    assert caption_problems("instagram", "#a " * 31)
    assert burned_text_problems(["visit www.example.com"])

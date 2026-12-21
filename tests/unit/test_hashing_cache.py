from storyforge.pipeline.cache import stage_cache_key
from storyforge.pipeline.hashing import canonical_json, normalise_text, sha256_text


def _key(**over: object) -> str:
    base: dict[str, object] = {
        "stage": "script",
        "code_version": 1,
        "inputs": {"a": "1"},
        "config": {"x": 1},
        "prompts": {"script/draft": "p"},
        "model": "m",
        "tools": {},
        "upstream": [],
    }
    base.update(over)
    return stage_cache_key(**base)  # type: ignore[arg-type]


def test_canonical_json_is_order_independent_and_rounds_floats() -> None:
    assert canonical_json({"b": 1, "a": 0.1234567891}) == canonical_json({"a": 0.123457, "b": 1})


def test_normalise_text_nfc_and_newlines() -> None:
    assert normalise_text("cafe\u0301\r\n") == normalise_text("caf\u00e9\n")
    assert sha256_text("a\r\nb") == sha256_text("a\nb")


def test_cache_key_changes_with_every_component() -> None:
    k = _key()
    assert _key() == k
    for change in (
        {"inputs": {"a": "2"}},
        {"config": {"x": 2}},
        {"prompts": {"script/draft": "q"}},
        {"model": "n"},
        {"code_version": 2},
        {"tools": {"ffmpeg": "7"}},
        {"upstream": [{"stage": "ideate", "key": "z"}]},
    ):
        assert _key(**change) != k, change

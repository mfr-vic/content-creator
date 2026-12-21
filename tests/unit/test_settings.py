from pathlib import Path

import pytest

from storyforge.settings import load_settings


def test_yaml_then_env_precedence(monkeypatch: pytest.MonkeyPatch) -> None:
    s = load_settings(Path("tests/fixtures/config_smoke.yaml"))
    assert s.llm.provider == "fake"
    monkeypatch.setenv("STORYFORGE_LLM__PROVIDER", "fixture")
    assert load_settings(Path("tests/fixtures/config_smoke.yaml")).llm.provider == "fixture"


def test_init_overrides_win(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STORYFORGE_COMMERCIAL", "true")
    assert (
        load_settings(Path("tests/fixtures/config_smoke.yaml"), commercial=False).commercial
        is False
    )


def test_secret_is_masked_and_never_in_snapshot(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-0123456789abcdef")
    s = load_settings(Path("tests/fixtures/config_smoke.yaml"))
    assert s.anthropic_api_key is not None
    assert "0123456789" not in repr(s)
    assert "0123456789" not in str(s.snapshot())


def test_slice_returns_dotted_keys() -> None:
    s = load_settings(Path("tests/fixtures/config_smoke.yaml"))
    sl = s.slice(["tts.engine", "critique"])
    assert sl["tts.engine"] == "fake"
    assert sl["critique"]["judge_samples"] == 1


def test_paths_dump_with_forward_slashes() -> None:
    # Config slices feed cache keys: the same config must hash the same on every OS.
    s = load_settings(Path("tests/fixtures/config_smoke.yaml"))
    dumped = s.model_dump(mode="json")
    assert dumped["components_file"] == "config/components.yaml"
    assert "\\" not in str(dumped)

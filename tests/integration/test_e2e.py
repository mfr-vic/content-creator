"""End-to-end runs through the CLI with the demo LLM and fake TTS.

The offline part (prepare to critique) needs nothing installed. The media part (voice to
publish) needs ffmpeg and ffprobe with libass and is marked ``integration`` and ``slow``.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from tests.conftest import ROOT, needs_ffmpeg
from typer.testing import CliRunner

from storyforge.cli import app
from storyforge.models.manifest import Manifest

CONFIG = str(ROOT / "tests/fixtures/config_smoke.yaml")
TOPIC = "Why octopuses have three hearts"
runner = CliRunner()


def _run(tmp_path: Path, *args: str) -> tuple[int, str]:
    res = runner.invoke(
        app,
        ["-c", CONFIG, *args],
        env={"STORYFORGE_RUNS_DIR": str(tmp_path)},
        catch_exceptions=False,
    )
    return res.exit_code, res.output


def _manifest(tmp_path: Path, run_id: str) -> Manifest:
    return Manifest.model_validate_json((tmp_path / run_id / "manifest.json").read_text("utf-8"))


def _status(tmp_path: Path, run_id: str) -> dict[str, str]:
    return {k: v.status for k, v in _manifest(tmp_path, run_id).stages.items()}


OFFLINE = ["prepare", "ideate", "script", "critique"]


def test_offline_run_caches_and_invalidates_downstream(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    code, out = _run(tmp_path, "run", TOPIC, "--until", "critique", "--run", "r1")
    assert code == 0, out
    assert all(_status(tmp_path, "r1")[s] == "succeeded" for s in OFFLINE)
    m = _manifest(tmp_path, "r1")
    assert m.stages["ideate"].decisions and m.stages["critique"].llm_calls

    code, _ = _run(tmp_path, "resume", "r1", "--until", "critique")
    assert code == 0
    assert all(_status(tmp_path, "r1")[s] == "cached" for s in OFFLINE)

    # A config key only critique reads reruns critique alone.
    monkeypatch.setenv("STORYFORGE_LLM__CRITIQUE_EFFORT", "low")
    code, _ = _run(tmp_path, "resume", "r1", "--until", "critique")
    st = _status(tmp_path, "r1")
    assert code == 0 and st["critique"] == "succeeded"
    assert [st[s] for s in OFFLINE[:3]] == ["cached"] * 3

    # A key script reads reruns script and everything after it that reads it.
    monkeypatch.setenv("STORYFORGE_LLM__SCRIPT_EFFORT", "low")
    code, _ = _run(tmp_path, "resume", "r1", "--until", "critique")
    st = _status(tmp_path, "r1")
    assert (st["prepare"], st["ideate"], st["script"], st["critique"]) == (
        "cached",
        "cached",
        "succeeded",
        "succeeded",
    )


def test_fake_keys_never_reach_the_run_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    secret = "sk-ant-FAKE-0123456789abcdefghij"
    monkeypatch.setenv("ANTHROPIC_API_KEY", secret)
    monkeypatch.setenv("PEXELS_API_KEY", "pexels-FAKE-9876543210")
    code, out = _run(tmp_path, "-v", "run", TOPIC, "--until", "critique", "--run", "s1")
    assert code == 0, out
    for p in (tmp_path / "s1").rglob("*"):
        if p.is_file():
            text = p.read_bytes()
            assert b"0123456789abcdefghij" not in text, p
            assert b"9876543210" not in text, p


def test_licence_gate_refusal_exits_3(tmp_path: Path) -> None:
    res = runner.invoke(
        app,
        [
            "-c",
            str(ROOT / "tests/fixtures/config_commercial_with_nc.yaml"),
            "run",
            TOPIC,
            "--until",
            "prepare",
        ],
        env={"STORYFORGE_RUNS_DIR": str(tmp_path)},
    )
    assert res.exit_code == 3


def test_missing_ffmpeg_exits_5(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from storyforge.stages import voice

    monkeypatch.setattr(voice.shutil, "which", lambda _name: None)
    code, _ = _run(tmp_path, "run", TOPIC, "--until", "voice", "--run", "m1")
    assert code == 5
    assert _status(tmp_path, "m1")["voice"] == "failed"
    # The failed stage folder is kept for inspection, never committed as output.
    assert list((tmp_path / "m1").glob("*voice.failed")), "failed stage folder not kept"


def test_report_and_schema_check(tmp_path: Path) -> None:
    code, _ = _run(tmp_path, "schema", "--check")
    assert code == 0, "run `uv run storyforge schema` and commit schemas/"
    code, _ = _run(tmp_path, "report", "missing-run")
    assert code == 2


@needs_ffmpeg
@pytest.mark.integration
@pytest.mark.slow
def test_full_run_to_publish_dry_run(tmp_path: Path) -> None:
    # A relative runs_dir, like the default `runs`: ffmpeg runs from the stage folder.
    try:
        runs = os.path.relpath(tmp_path, ROOT)
    except ValueError:  # another drive on Windows
        runs = str(tmp_path)
    res = runner.invoke(
        app,
        ["-c", CONFIG, "run", TOPIC, "--until", "assemble", "--run", "f1"],
        env={"STORYFORGE_RUNS_DIR": runs},
        catch_exceptions=False,
    )
    code, out = res.exit_code, res.output
    assert code == 0, out
    final = tmp_path / "f1" / "07_assemble" / "final.mp4"
    from storyforge.media.ffprobe import info, probe

    mi = info(probe(final))
    assert (mi.width, mi.height, mi.vcodec, mi.acodec, mi.pix_fmt) == (
        108,
        192,
        "h264",
        "aac",
        "yuv420p",
    )
    m = _manifest(tmp_path, "f1")
    assert m.totals.output_duration_s and m.totals.output_duration_s > 5
    report = json.loads((tmp_path / "f1/06_verify/report.json").read_text("utf-8"))
    assert report["passed"] is True

    code, _ = _run(tmp_path, "stage", "publish", "f1")
    assert code == 4  # no approval yet
    code, out = _run(tmp_path, "approve", "f1", "--yes", "--by", "tester")
    assert code == 0, out
    code, out = _run(tmp_path, "stage", "publish", "f1")
    assert code == 0, out
    upload = json.loads((tmp_path / "f1/08_publish/upload.json").read_text("utf-8"))
    modes = {r["platform"]: r["mode"] for r in upload["results"]}
    assert modes == {"youtube": "dry_run", "tiktok": "manual", "instagram": "manual"}
    assert (tmp_path / "f1/08_publish/tiktok_checklist.md").exists()

    # a changed file invalidates the approval
    final.write_bytes(final.read_bytes() + b"\0")
    code, _ = _run(tmp_path, "stage", "publish", "f1", "--force")
    assert code == 4

    # everything up to assemble is cached on a second run
    code, _ = _run(tmp_path, "resume", "f1", "--until", "verify")
    assert all(s == "cached" for s in list(_status(tmp_path, "f1").values())[:7])

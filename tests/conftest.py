"""Shared fixtures. No test reaches the network or a paid API unless marked ``live``."""

from __future__ import annotations

import os
import shutil
import socket
from collections.abc import Iterator
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SECRET_ENV = (
    "ANTHROPIC_API_KEY",
    "PEXELS_API_KEY",
    "PIXABAY_API_KEY",
    "GEMINI_API_KEY",
    "OMNIVOICE_API_KEY",
)
HAS_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None
needs_ffmpeg = pytest.mark.skipif(not HAS_FFMPEG, reason="ffmpeg/ffprobe not on PATH")


@pytest.fixture(autouse=True)
def _isolate(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Iterator[None]:
    monkeypatch.chdir(ROOT)  # config paths in settings are relative to the repository
    for k in list(os.environ):
        if k in SECRET_ENV or k.startswith("STORYFORGE_"):
            monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("STORYFORGE_CAS_DIR", str(tmp_path / "cas"))
    if "live" not in request.keywords:

        def guard(*_a: object, **_k: object) -> None:
            raise RuntimeError("network access in a non-live test")

        monkeypatch.setattr(socket.socket, "connect", guard)
    yield


@pytest.fixture
def smoke_settings(tmp_path: Path):
    from storyforge.settings import load_settings

    return load_settings(ROOT / "tests/fixtures/config_smoke.yaml", runs_dir=tmp_path / "runs")


@pytest.fixture
def lib():
    from storyforge.principles.library import PrincipleLibrary

    return PrincipleLibrary.load(ROOT / "principles")

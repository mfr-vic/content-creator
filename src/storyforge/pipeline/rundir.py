"""Run directory layout and path safety (spec sections 5 and 13)."""

from __future__ import annotations

import re
import unicodedata
from datetime import UTC, datetime
from pathlib import Path

from storyforge.pipeline.hashing import sha256_text

STAGE_DIRS = {
    "prepare": "00_prepare",
    "ideate": "01_ideate",
    "script": "02_script",
    "critique": "03_critique",
    "voice": "04_voice",
    "visuals": "05_visuals",
    "verify": "06_verify",
    "assemble": "07_assemble",
    "publish": "08_publish",
}


class UnsafePathError(ValueError):
    pass


def new_run_id(topic: str, now: datetime | None = None) -> str:
    """``YYYYMMDD-HHMMSS-<6 hex of brief hash>``."""
    now = now or datetime.now(UTC)
    return f"{now:%Y%m%d-%H%M%S}-{sha256_text(topic)[:6]}"


def slugify(text: str, max_len: int = 48) -> str:
    """Slug against ``[a-z0-9-]`` for any filename derived from LLM output or scraped text."""
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    t = re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")
    return (t[:max_len].rstrip("-")) or "untitled"


class RunDir:
    def __init__(self, root: Path) -> None:
        # Absolute: tools run with the stage folder as cwd, so relative paths would break.
        self.root = root.resolve()

    @property
    def manifest(self) -> Path:
        return self.root / "manifest.json"

    @property
    def lock(self) -> Path:
        return self.root / ".lock"

    @property
    def snapshot(self) -> Path:
        return self.root / "config.snapshot.yaml"

    @property
    def logs(self) -> Path:
        return self.root / "logs"

    @property
    def llm(self) -> Path:
        return self.root / "llm"

    def stage(self, name: str) -> Path:
        return self.root / STAGE_DIRS[name]

    def file(self, stage: str, name: str) -> Path:
        return self.stage(stage) / name

    def rel(self, path: Path) -> str:
        return path.resolve().relative_to(self.root.resolve()).as_posix()

    def inside(self, relative: str) -> Path:
        """Resolve ``relative`` and refuse anything that escapes the run directory."""
        p = (self.root / relative).resolve()
        if not p.is_relative_to(self.root.resolve()):
            raise UnsafePathError(f"{relative!r} escapes the run directory")
        return p

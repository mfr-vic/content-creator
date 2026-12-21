"""Manifest load/save with forward-only migrations (spec section 5, migration rules).

Bump ``schema_version`` on any removal, rename or type change. Migrations are pure
dict-to-dict functions with one golden fixture each; the old file is copied to
``manifest.v<N>.json.bak`` before it is rewritten.
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

from storyforge.models.manifest import MANIFEST_SCHEMA_VERSION, Manifest
from storyforge.proc.atomic import atomic_write_json

Migration = Callable[[dict[str, Any]], dict[str, Any]]

# Version 1 is the first released shape, so there is nothing to migrate yet.
# Add ``{1: _v1_to_v2}`` here together with a golden fixture when v2 ships.
MIGRATIONS: dict[int, Migration] = {}
CURRENT = MANIFEST_SCHEMA_VERSION


class ManifestTooNewError(RuntimeError):
    def __init__(self, version: int) -> None:
        super().__init__(
            f"manifest schema v{version} is newer than this storyforge (v{CURRENT}); upgrade"
        )


def migrate(
    raw: dict[str, Any], migrations: dict[int, Migration] | None = None, current: int = CURRENT
) -> dict[str, Any]:
    steps = MIGRATIONS if migrations is None else migrations
    v = int(raw.get("schema_version", 1))
    if v > current:
        raise ManifestTooNewError(v)
    while v < current:
        raw = steps[v](raw)
        v += 1
        raw["schema_version"] = v
    return raw


def load_manifest(path: Path) -> Manifest:
    raw = json.loads(path.read_text("utf-8"))
    v = int(raw.get("schema_version", 1))
    if v < CURRENT:
        shutil.copy2(path, path.with_name(f"manifest.v{v}.json.bak"))
    return Manifest.model_validate(migrate(raw))


def save_manifest(path: Path, manifest: Manifest) -> None:
    atomic_write_json(path, manifest)

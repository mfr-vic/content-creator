import json
import re
from pathlib import Path

import pytest

from storyforge.models.common import Decision
from storyforge.pipeline.manifest_io import ManifestTooNewError, load_manifest, migrate


def test_migration_chain_applies_in_order() -> None:
    steps = {
        1: lambda r: {**r, "schema_version": 2, "a": 1},
        2: lambda r: {**r, "schema_version": 3, "b": r["a"] + 1},
    }
    out = migrate({"schema_version": 1}, steps, current=3)
    assert out == {"schema_version": 3, "a": 1, "b": 2}


def test_too_new_manifest_is_refused(tmp_path: Path) -> None:
    p = tmp_path / "manifest.json"
    p.write_text(json.dumps({"schema_version": 99}), encoding="utf-8")
    with pytest.raises(ManifestTooNewError):
        load_manifest(p)


def test_every_decided_by_used_in_src_is_valid() -> None:
    src = Path(__file__).resolve().parents[2] / "src"
    used = {
        m
        for f in src.rglob("*.py")
        for m in re.findall(r'decided_by="(\w+)"', f.read_text(encoding="utf-8"))
    }
    assert used
    for who in used:
        Decision(id="x", stage="s", choice="c", rationale="r", decided_by=who)

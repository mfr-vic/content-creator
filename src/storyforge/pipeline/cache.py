"""Stage cache keys (spec section 6, caching and resumability).

Hash file contents, never paths or mtimes; include only the config keys a stage reads;
include upstream keys and upstream output hashes so invalidation cascades, including after
a ``--force`` rerun that produced different output.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from storyforge.pipeline.hashing import canonical_json, sha256_bytes, sha256_file


def hash_inputs(files: Mapping[str, Path]) -> dict[str, str]:
    out: dict[str, str] = {}
    for name in sorted(files):
        p = files[name]
        if p.is_dir():
            for child in sorted(p.rglob("*")):
                if child.is_file():
                    out[f"{name}/{child.relative_to(p).as_posix()}"] = sha256_file(child)
        elif p.exists():
            out[name] = sha256_file(p)
    return out


def stage_cache_key(
    *,
    stage: str,
    code_version: int,
    inputs: Mapping[str, str],
    config: Mapping[str, Any],
    prompts: Mapping[str, str],
    model: str | None,
    tools: Mapping[str, str],
    upstream: list[dict[str, Any]],
) -> str:
    return sha256_bytes(
        canonical_json(
            {
                "stage": stage,
                "code_version": code_version,
                "inputs": dict(inputs),
                "config": dict(config),
                "prompts": dict(prompts),
                "model": model,
                "tools": dict(tools),
                "upstream": upstream,
            }
        )
    )

"""Versioned Jinja2 prompt files with front matter (spec section 6, prompt files).

``prompts/<stage>/<name>.v<N>.j2``, never edited after release: a change creates the next
version file. Front matter sits in a leading ``{#--- ... ---#}`` comment.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from storyforge.pipeline.hashing import sha256_bytes, sha256_text

FRONT = re.compile(r"\A\{#---\n(.*?)\n---#\}\n?", re.DOTALL)
NAME = re.compile(r"^(?P<name>[a-z0-9_]+)\.v(?P<v>\d+)\.j2$")


class PromptNotFoundError(LookupError):
    pass


@dataclass(frozen=True)
class Prompt:
    id: str
    version: int
    path: Path
    meta: dict[str, Any]
    template_sha256: str
    relpath: str


class PromptLibrary:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.env = Environment(
            loader=FileSystemLoader(str(root)),
            undefined=StrictUndefined,
            autoescape=False,  # noqa: S701 - prompts are plain text, never HTML
            keep_trailing_newline=True,
            trim_blocks=True,
            lstrip_blocks=True,
        )
        self._cache: dict[str, Prompt] = {}

    def get(self, prompt_id: str, version: int | None = None) -> Prompt:
        key = f"{prompt_id}@{version}"
        if key in self._cache:
            return self._cache[key]
        folder, _, name = prompt_id.rpartition("/")
        d = self.root / folder
        candidates: list[tuple[int, Path]] = []
        if d.is_dir():
            for p in d.iterdir():
                m = NAME.match(p.name)
                if m and m["name"] == name:
                    candidates.append((int(m["v"]), p))
        if version is not None:
            candidates = [c for c in candidates if c[0] == version]
        if not candidates:
            raise PromptNotFoundError(f"no prompt file for {prompt_id!r} under {self.root}")
        v, path = max(candidates)
        raw = path.read_bytes()
        m2 = FRONT.match(raw.decode("utf-8"))
        meta: dict[str, Any] = yaml.safe_load(m2.group(1)) if m2 else {}
        if meta.get("id", prompt_id) != prompt_id or int(meta.get("version", v)) != v:
            raise ValueError(f"front matter of {path} disagrees with its file name")
        rel = path.relative_to(self.root).as_posix()
        prompt = Prompt(prompt_id, v, path, meta, sha256_bytes(raw), rel)
        self._cache[key] = prompt
        return prompt

    def render(self, prompt: Prompt, variables: dict[str, Any]) -> str:
        text = self.env.get_template(prompt.relpath).render(**variables)
        return FRONT.sub("", text, count=1).strip() + "\n"

    def render_id(self, prompt_id: str, variables: dict[str, Any]) -> tuple[Prompt, str, str]:
        p = self.get(prompt_id)
        text = self.render(p, variables)
        return p, text, sha256_text(text)

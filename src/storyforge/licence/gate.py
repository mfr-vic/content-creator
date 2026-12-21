"""Licence gate (spec section 4, gate rules).

1. Every component referenced by the resolved configuration must exist in the registry.
2. In commercial mode, any enabled component with ``commercial_use: false``,
   ``verified_on: null`` or an unknown licence refuses the run.
3. In non-commercial mode the gate warns and records.
4. Every asset carries ``licence`` and ``commercial_use``; verify reruns the gate on them.
5. The manifest stores ``commercial`` and the component map for later audit.
6. The gate runs at CLI start, before assemble and before publish; refusal exits 3.

Run as ``python -m storyforge.licence.gate`` for CI.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Literal

import yaml
from pydantic import BaseModel, ConfigDict

if TYPE_CHECKING:
    from storyforge.models.common import Asset
    from storyforge.settings import Settings

EXIT_GATE = 3


class Component(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: str
    licence: str
    commercial_use: bool
    source: str | None = None
    pinned_commit: str | None = None
    verified_on: date | None = None


class Registry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal[1] = 1
    components: dict[str, Component]

    @classmethod
    def load(cls, path: Path) -> Registry:
        return cls.model_validate(yaml.safe_load(path.read_text("utf-8")))


class GateRefusedError(RuntimeError):
    def __init__(self, result: GateResult) -> None:
        self.result = result
        super().__init__("licence gate refused:\n  " + "\n  ".join(result.errors))


@dataclass
class GateResult:
    commercial: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    components: dict[str, str] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.errors

    def raise_if_refused(self) -> GateResult:
        if self.errors:
            raise GateRefusedError(self)
        return self


UNKNOWN_LICENCES = {"", "unknown", "per-model", "uploader-label"}

STOCK_PROVIDER_IDS = {"pexels", "pixabay", "coverr"}
ROUTE_COMPONENTS: dict[str, list[str]] = {
    "title_card": ["title-card"],
    "test": ["testsrc"],
    "gameplay": ["gameplay-clips"],
    "gbro": ["gbro-collage-broll", "gemini-omni"],
    "opuscar": ["lemo-opuscar"],
    "onetake": ["onetake"],
}


def enabled_components(settings: Settings) -> list[str]:
    """Component ids the resolved configuration would use."""
    ids: list[str] = []
    ids.append(
        {
            "anthropic": "anthropic-api",
            "fake": "fake-llm",
            "fixture": "fake-llm",
            "ollama": "ollama-local",
        }[settings.llm.provider]
    )
    tts = settings.tts
    if tts.engine == "kokoro":
        ids += ["kokoro-82m", "espeak-ng"]
    elif tts.engine == "voicestudio":
        ids += ["voicestudio-app", tts.voicestudio.engine_component]
    else:
        ids.append("fake-tts")
    needs_aligner = tts.engine == "voicestudio" or tts.lang_code not in ("a", "b")
    if needs_aligner and tts.aligner != "native":
        ids.append(
            {"ctc": "ctc-forced-aligner-mms", "faster-whisper": "faster-whisper"}[tts.aligner]
        )
    for route in settings.visuals.routes:
        if route == "stock_video":
            ids += settings.visuals.stock_video_providers
        elif route == "stock_photo":
            ids += settings.visuals.stock_photo_providers
        else:
            ids += ROUTE_COMPONENTS.get(route, [route])
    ids.append("montserrat")
    return list(dict.fromkeys(ids))


def _judge(
    cid: str, comp: Component | None, commercial: bool, result: GateResult, what: str
) -> None:
    if comp is None:
        result.errors.append(f"{what} {cid!r} is not in the component registry")
        return
    result.components[cid] = comp.licence
    problems = []
    if not comp.commercial_use:
        problems.append(f"licence {comp.licence} does not allow commercial use")
    if comp.verified_on is None:
        problems.append("licence not verified (verified_on: null)")
    if comp.licence.strip().lower() in UNKNOWN_LICENCES:
        problems.append(f"licence {comp.licence!r} is unknown")
    for p in problems:
        msg = f"{what} {cid!r}: {p}"
        (result.errors if commercial else result.warnings).append(msg)


def check_config(settings: Settings, registry: Registry, *, commercial: bool) -> GateResult:
    result = GateResult(commercial=commercial)
    for cid in enabled_components(settings):
        _judge(cid, registry.components.get(cid), commercial, result, "component")
    return result


def check_assets(assets: Iterable[Asset], registry: Registry, *, commercial: bool) -> GateResult:
    result = GateResult(commercial=commercial)
    for a in assets:
        if a.component is not None:
            _judge(
                a.component,
                registry.components.get(a.component),
                commercial,
                result,
                "asset source",
            )
        if commercial and not a.commercial_use:
            result.errors.append(
                f"asset {a.path}: licence {a.licence} does not allow commercial use"
            )
        elif not a.commercial_use:
            result.warnings.append(f"asset {a.path}: non-commercial licence {a.licence}")
    return result


# --- Python dependency licences (pip-licenses output) ---------------------------------------

PERMISSIVE = re.compile(
    r"\b(MIT|BSD|Apache|ISC|PSF|Python Software Foundation|MPL|Mozilla|Unlicense|CC0|"
    r"Zlib|HPND|0BSD|LGPL|Lesser General Public|Historical Permission|"
    r"The Unlicense|Public Domain)\b",
    re.IGNORECASE,
)


def check_python_licences(
    entries: Sequence[dict[str, str]],
    overrides: dict[str, str],
    *,
    commercial: bool,
    dev_only: dict[str, str] | None = None,
) -> GateResult:
    """``dev_only`` maps packages that are development tooling, never imported by storyforge
    or shipped with a video, to the reason; they are reported but not judged."""
    result = GateResult(commercial=commercial)
    dev = dev_only or {}
    for e in entries:
        name = e.get("Name", "")
        if name.lower() in dev:
            result.components[f"py:{name}"] = f"{e.get('License', '')} (dev-only)"
            result.warnings.append(f"python package {name}: dev-only ({dev[name.lower()]})")
            continue
        lic = overrides.get(name.lower()) or e.get("License", "")
        result.components[f"py:{name}"] = lic
        if lic.strip().upper() in {"", "UNKNOWN"}:
            result.errors.append(f"python package {name}: empty licence metadata; add an override")
        elif not PERMISSIVE.search(lic):
            msg = f"python package {name}: licence {lic!r} is not on the allowlist"
            (result.errors if commercial else result.warnings).append(msg)
    return result


def load_overrides(path: Path, section: str = "overrides") -> dict[str, str]:
    if not path.exists():
        return {}
    raw = yaml.safe_load(path.read_text("utf-8")) or {}
    return {str(k).lower(): str(v) for k, v in (raw.get(section) or {}).items()}


def main(argv: Sequence[str] | None = None) -> int:
    from storyforge.settings import load_settings  # noqa: PLC0415

    ap = argparse.ArgumentParser(prog="python -m storyforge.licence.gate")
    ap.add_argument("--config", type=Path, default=Path("config/storyforge.yaml"))
    ap.add_argument("--components", type=Path, default=None)
    ap.add_argument("--pip-licenses", type=Path, default=None)
    ap.add_argument("--overrides", type=Path, default=Path("config/licence_overrides.yaml"))
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--commercial", dest="commercial", action="store_true", default=None)
    mode.add_argument("--non-commercial", dest="commercial", action="store_false")
    args = ap.parse_args(argv)

    settings = load_settings(args.config)
    commercial = settings.commercial if args.commercial is None else args.commercial
    registry = Registry.load(args.components or settings.components_file)
    results = [check_config(settings, registry, commercial=commercial)]
    if args.pip_licenses:
        entries = json.loads(args.pip_licenses.read_text("utf-8"))
        results.append(
            check_python_licences(
                entries,
                load_overrides(args.overrides),
                commercial=commercial,
                dev_only=load_overrides(args.overrides, "dev_only"),
            )
        )
    errors = [e for r in results for e in r.errors]
    warnings = [w for r in results for w in r.warnings]
    for w in warnings:
        print(f"warning: {w}")
    for e in errors:
        print(f"REFUSED: {e}", file=sys.stderr)
    mode_s = "commercial" if commercial else "non-commercial"
    print(f"licence gate ({mode_s}): {'refused' if errors else 'passed'}")
    return EXIT_GATE if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())

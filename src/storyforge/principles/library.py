"""Loader for the principles library under ``principles/`` (spec section 8).

Each rule has an id, a label (F = study finding, P = proposed default, L = practitioner
lore), a source, a check and a severity. No rule labelled P or L may be described as
proven in generated videos or documentation.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

Severity = Literal["reject", "warn", "log", "doc", "config"]
CheckKind = Literal["deterministic", "descriptor", "llm_judge", "ideate", "manual", "doc"]
RULE_FILES = (
    "hooks.yaml",
    "arcs.yaml",
    "tension.yaml",
    "templates.yaml",
    "creativity.yaml",
    "multimedia.yaml",
    "narrative.yaml",
    "ethics.yaml",
)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Check(Strict):
    kind: CheckKind
    prompt: str | None = None
    params: dict[str, Any] = {}


class Rule(Strict):
    id: str
    label: str = Field(pattern=r"^(F|P|L)(/(F|P|L))?$")
    from_memory: bool = False
    source: str
    statement: str
    check: Check
    severity: Severity
    applies_when: dict[str, str] = {}

    def applies(self, context: dict[str, str]) -> bool:
        return all(context.get(k) == v for k, v in self.applies_when.items())


class TemplateBeat(Strict):
    name: str
    function: Literal["hook", "setup", "escalation", "turn", "payoff", "cta"]
    share: float
    required: bool = True


class Template(Strict):
    id: str
    source: str
    from_memory: bool = True
    check: str
    max_duration_s: float | None = None
    min_duration_s: float | None = None
    story: bool = True  # stories have a mid-story tension peak; explainers do not
    beats: list[TemplateBeat]


class Arc(Strict):
    id: str
    name: str
    shape: list[float]  # control points, resampled per beat
    description: str
    min_beats: int = 3


class TensionModeDef(Strict):
    id: str
    definition: str
    prompt_hint: str


class HardRule(Strict):
    id: str
    description: str
    inverse: str | None = None
    params: dict[str, Any] = {}


class SoftTarget(Strict):
    target: float
    tolerance: float


class StyleCard(Strict):
    id: str
    lineage: str | None = None
    description: str = ""
    hard_rules: list[str]
    soft_targets: dict[str, SoftTarget]
    banned: list[str] = []
    exemplars: list[str] = []


class PrincipleLibrary(Strict):
    root: Path
    rules: dict[str, Rule]
    templates: dict[str, Template]
    arcs: dict[str, Arc]
    tension_modes: dict[str, TensionModeDef]
    hard_rules: dict[str, HardRule]
    styles: dict[str, StyleCard]

    @classmethod
    def load(cls, root: Path) -> PrincipleLibrary:
        rules: dict[str, Rule] = {}
        extra: dict[str, list[Any]] = {
            "templates": [],
            "arcs": [],
            "tension_modes": [],
            "hard_rules": [],
        }
        for fname in RULE_FILES:
            p = root / fname
            if not p.exists():
                continue
            data = yaml.safe_load(p.read_text("utf-8")) or {}
            for raw in data.get("rules", []):
                r = Rule.model_validate(raw)
                if r.id in rules:
                    raise ValueError(f"duplicate rule id {r.id} in {fname}")
                rules[r.id] = r
            for k in extra:
                extra[k] += data.get(k, [])
        styles = {}
        for sp in sorted((root / "styles").glob("*.yaml")):
            card = StyleCard.model_validate(yaml.safe_load(sp.read_text("utf-8")))
            styles[card.id] = card
        return cls(
            root=root,
            rules=rules,
            templates={t["id"]: Template.model_validate(t) for t in extra["templates"]},
            arcs={a["id"]: Arc.model_validate(a) for a in extra["arcs"]},
            tension_modes={
                m["id"]: TensionModeDef.model_validate(m) for m in extra["tension_modes"]
            },
            hard_rules={h["id"]: HardRule.model_validate(h) for h in extra["hard_rules"]},
            styles=styles,
        )

    def files(self) -> dict[str, Path]:
        """Every file the library reads, for stage cache keys."""
        out = {f"principles/{f}": self.root / f for f in RULE_FILES if (self.root / f).exists()}
        out["principles/styles"] = self.root / "styles"
        out["principles/lexicons"] = self.root / "lexicons"
        return out

    def lexicon(self, name: str) -> set[str]:
        from storyforge.principles.text import load_lexicon  # noqa: PLC0415

        return load_lexicon(self.root / "lexicons" / f"{name}.txt")


def principle_files(root: Path) -> dict[str, Path]:
    out = {f"principles/{f}": root / f for f in RULE_FILES}
    out["principles/styles"] = root / "styles"
    out["principles/lexicons"] = root / "lexicons"
    return {k: v for k, v in out.items() if v.exists()}

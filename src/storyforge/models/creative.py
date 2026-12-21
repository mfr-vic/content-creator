"""Stage artefacts that record creative choices and rule outcomes."""

from __future__ import annotations

from typing import Literal

from storyforge.models.common import ArcId, Frozen, Idea, IdeationMode, TensionMode

RuleStatus = Literal["pass", "fail", "warn", "skipped", "not_evaluated"]


class Chosen(Frozen):
    """``01_ideate/chosen.json``: the selected idea plus every structural choice."""

    schema_version: Literal[1] = 1
    idea: Idea
    template: str
    arc: ArcId
    tension_mode: TensionMode
    style_card: str
    mode: IdeationMode
    transformed_rule: str | None = None
    constraint: str | None = None  # constraint operator: required concrete noun / formal rule
    banned_words: list[str] = []  # defamiliarize / remote-association operator
    visual_style: str | None = None  # lemo-opuscar style slug when that route is used


class RuleResult(Frozen):
    rule_id: str
    label: str
    severity: str
    status: RuleStatus
    detail: str = ""
    value: float | None = None
    spread: float | None = None  # max-min across judge samples


class PoolStats(Frozen):
    fluency: int  # valid ideas
    flexibility: int  # clusters (distinct directions represented)
    originality: float  # mean novelty
    elaboration: float  # concrete details per idea
    mean_pairwise_distance: float
    min_pairwise_distance: float


class Ideas(Frozen):
    schema_version: Literal[1] = 1
    directions: list[str]
    default_idea: str
    ideas: list[Idea]
    dropped: list[str] = []  # ids removed as near-duplicates or over budget
    pool: PoolStats
    embedder: str
    rules: list[RuleResult] = []


class CritiqueRound(Frozen):
    round: int
    results: list[RuleResult]
    blocking: list[str]


class CritiqueReport(Frozen):
    schema_version: Literal[1] = 1
    rounds: list[CritiqueRound]
    passed: bool
    final_blocking: list[str] = []


class Revision(Frozen):
    round: int
    reason: list[str]
    action: Literal["revise", "regenerate"]
    title_before: str
    title_after: str


class VerifyCheck(Frozen):
    id: str
    label: Literal["fact", "proposed", "lore", "rule", "third-party", "non-commercial tool"]
    status: RuleStatus
    blocking: bool
    detail: str = ""


class VerifyReport(Frozen):
    schema_version: Literal[1] = 1
    checks: list[VerifyCheck]
    passed: bool

"""Frozen artefact models shared by every stage (spec section 5)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)


Sha256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Seconds = Annotated[float, Field(ge=0)]

Platform = Literal["youtube_shorts", "tiktok", "reels"]
IdeationMode = Literal["explore", "combine", "transform"]
TensionMode = Literal["suspense", "curiosity", "surprise", "none"]
BeatFunction = Literal["hook", "setup", "escalation", "turn", "payoff", "cta"]
ArcId = Literal["rags_to_riches", "tragedy", "man_in_a_hole", "icarus", "cinderella", "oedipus"]


class Source(Frozen):
    url: str
    title: str | None = None
    retrieved_at: datetime
    excerpt_sha256: Sha256  # hash of the stored text, not the text itself
    trust: Literal["untrusted", "curated"] = "untrusted"


class Brief(Frozen):
    schema_version: Literal[1] = 1
    topic: str
    audience: str
    platform: Platform
    target_duration_s: Annotated[float, Field(gt=5, le=180)]
    language: str = "en"
    key_facts: list[str] = []
    sources: list[Source] = []
    constraints: list[str] = []


class Decision(Frozen):
    """One creative decision with its recorded rationale."""

    id: str  # e.g. "script.hook.choice"
    stage: str
    choice: str
    alternatives: list[str] = []
    rationale: str
    principle_refs: list[str] = []  # rule ids from the principles library
    decided_by: Literal["llm", "rule", "config", "human"]
    confidence: Annotated[float, Field(ge=0, le=1)] | None = None


class Idea(Frozen):
    id: str
    premise: str
    hook: str
    angle: str
    emotional_target: str
    score: Annotated[float, Field(ge=0, le=10)] | None = None
    rationale: str
    # principles-library extension (spec section 5 table)
    mode: IdeationMode = "explore"
    operator: str | None = None
    direction: str | None = None
    input_space_a: str | None = None
    input_space_b: str | None = None
    mapping: str | None = None
    novelty: float | None = None
    usefulness: float | None = None
    hook_archetype: str | None = None


class Beat(Frozen):
    id: str
    function: BeatFunction
    name: str = ""
    summary: str
    target_start_s: Seconds
    target_end_s: Seconds
    story_time_index: int | None = None

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.target_end_s <= self.target_start_s:
            raise ValueError("beat end must follow start")
        return self


class BeatSheet(Frozen):
    schema_version: Literal[1] = 1
    idea_id: str
    structure: str  # template id, e.g. "todorov"
    arc: ArcId | None = None
    tension_mode: TensionMode = "none"
    beats: list[Beat]


class ScriptLine(Frozen):
    id: str  # "L003"
    beat_id: str
    text: str
    voice: str = "af_heart"
    speed: Annotated[float, Field(gt=0.5, lt=2.0)] = 1.0
    visual_intent: str | None = None
    on_screen_text: str | None = None


class Script(Frozen):
    schema_version: Literal[1] = 1
    title: str
    lines: list[ScriptLine]
    hook_question: str = ""
    payoff_sentence: str = ""
    style_card_id: str | None = None
    transformed_rule: str | None = None
    fabula: list[str] | None = None

    @property
    def narration(self) -> str:
        return " ".join(line.text for line in self.lines)


class WordTiming(Frozen):
    line_id: str
    index: int
    word: str
    start_s: Seconds
    end_s: Seconds

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.end_s < self.start_s:
            raise ValueError("word end before start")
        return self


class Asset(Frozen):
    path: str  # relative to the run directory
    sha256: Sha256
    licence: str  # SPDX id or named licence, e.g. "Pexels-License"
    commercial_use: bool
    component: str | None = None  # registry id the asset came from
    attribution: str | None = None
    source_url: str | None = None


class Shot(Frozen):
    id: str
    line_ids: list[str]
    kind: Literal[
        "stock_video", "stock_image", "agent_render", "collage", "title_card", "test", "gameplay"
    ]
    start_s: Seconds
    end_s: Seconds
    asset: Asset | None = None
    source_in_s: Seconds = 0.0  # offset into the source clip (logged window for gameplay)
    query: str | None = None  # stock search query, used by the contiguity check
    params: dict[str, str] = {}  # route parameters, e.g. title-card colours
    generator: str | None = None  # component id that produced it
    prompt_ref: str | None = None

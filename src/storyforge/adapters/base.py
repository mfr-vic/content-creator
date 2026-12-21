"""Route adapter contract for the visuals stage.

Each route turns one shot request into a source the assemble stage can render. Agent-skill
routes split their work into three phases so that only one depends on an LLM (spec 7, stage 5):
``prepare()`` checks the environment, ``author()`` makes the headless agent call, ``collect()``
re-renders or verifies deterministically and copies the result. Plain routes implement only
``available()`` and ``fetch()``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, Protocol

if TYPE_CHECKING:
    from storyforge.pipeline.context import StageContext

ShotKind = Literal[
    "stock_video", "stock_image", "agent_render", "collage", "title_card", "test", "gameplay"
]


class RouteUnavailableError(RuntimeError):
    """The route cannot serve this shot; the router falls through to the next route."""


@dataclass(frozen=True)
class ShotRequest:
    shot_id: str
    index: int
    line_ids: list[str]
    text: str
    query: str
    duration_s: float


@dataclass
class Fetched:
    kind: ShotKind
    component: str
    local_path: Path | None = None  # file in the stage's assets/ folder, if any
    source_in_s: float = 0.0
    params: dict[str, str] = field(default_factory=dict)
    credit: dict[str, Any] = field(default_factory=dict)  # one credits.json entry


class Route(Protocol):
    name: str

    def available(self, ctx: StageContext) -> str | None:
        """None when usable, otherwise the reason it is skipped."""
        ...

    def fetch(self, ctx: StageContext, req: ShotRequest) -> Fetched: ...


@dataclass(frozen=True)
class AgentJob:
    session_id: str | None
    cost_usd: float
    workdir: Path


class AgentSkillAdapter(Protocol):
    """Three-phase adapter for headless agent skills (gbro, lemo-opuscar, onetake)."""

    name: str
    component: str

    def prepare(self, ctx: StageContext) -> str | None: ...
    def author(self, ctx: StageContext, req: ShotRequest) -> AgentJob: ...
    def collect(self, ctx: StageContext, req: ShotRequest, job: AgentJob) -> Fetched: ...

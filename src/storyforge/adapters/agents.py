"""Shared pieces of the agent-skill adapters (gbro, lemo-opuscar, onetake).

These adapters are boundaries only in this version: ``prepare()`` reports why the route is
not usable, so the router falls through. The contract, the registry entries and the gate
behaviour are in place; ``author()`` would call the Claude Agent SDK as in spec 9.3, inside a
dedicated HOME and a per-shot working folder, with a wall-clock timeout and max_budget_usd.
"""

from __future__ import annotations

import shutil
from typing import TYPE_CHECKING

from storyforge.adapters.base import AgentJob, Fetched, RouteUnavailableError, ShotRequest

if TYPE_CHECKING:
    from storyforge.pipeline.context import StageContext


class AgentSkillRoute:
    """Route wrapper: prepare, author, collect. Subclasses set the fields below."""

    name = "agent"
    component = ""
    skill = ""
    install_hint = ""
    non_commercial = False

    def prepare(self, ctx: StageContext) -> str | None:
        if self.non_commercial and ctx.settings.commercial:
            return f"{self.skill} is non-commercial and this run is commercial"
        if shutil.which("claude") is None:
            return "the claude CLI is not on PATH"
        try:
            import claude_agent_sdk  # noqa: F401, PLC0415
        except ImportError:
            return "claude-agent-sdk is not installed (uv sync --extra agent)"
        return f"{self.skill}: adapter boundary only in this version; {self.install_hint}"

    def available(self, ctx: StageContext) -> str | None:
        return self.prepare(ctx)

    def author(self, ctx: StageContext, req: ShotRequest) -> AgentJob:
        raise RouteUnavailableError(f"{self.skill}: author() is not implemented")

    def collect(self, ctx: StageContext, req: ShotRequest, job: AgentJob) -> Fetched:
        raise RouteUnavailableError(f"{self.skill}: collect() is not implemented")

    def fetch(self, ctx: StageContext, req: ShotRequest) -> Fetched:
        reason = self.prepare(ctx)
        if reason:
            raise RouteUnavailableError(reason)
        job = self.author(ctx, req)
        ctx.extra["agent_cost_usd"] = float(ctx.extra.get("agent_cost_usd", 0.0)) + job.cost_usd
        return self.collect(ctx, req, job)

"""Run manifest: the single source of truth for run state (spec section 5)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from storyforge.models.common import Decision, Frozen, Sha256

StageStatus = Literal["pending", "running", "succeeded", "failed", "skipped", "cached"]


class LLMCallRecord(Frozen):
    call_id: str
    stage: str
    provider: str
    model: str  # exact model ID sent
    response_model: str | None = None  # model ID the API reports having served
    prompt_id: str  # "script/draft"
    prompt_version: int
    prompt_template_sha256: Sha256
    rendered_prompt_sha256: Sha256
    system_sha256: Sha256 | None = None
    output_schema_sha256: Sha256 | None = None
    params: dict[str, str | int | float | bool | None]  # effort, max_tokens, thinking, ...
    request_id: str | None = None
    stop_reason: str | None = None
    input_tokens: int = 0
    cache_creation_input_tokens: int = 0
    cache_read_input_tokens: int = 0
    output_tokens: int = 0
    thinking_tokens: int | None = None
    cost_usd: float | None = None
    duration_s: float


class ToolRun(Frozen):
    argv: list[str]
    cwd: str
    exit_code: int | None
    timed_out: bool = False
    duration_s: float
    log_path: str
    tool_version: str | None = None


class StageRecord(Frozen):
    name: str
    status: StageStatus
    cache_key: Sha256 | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    duration_s: float | None = None
    attempts: int = 0
    inputs: dict[str, Sha256] = {}
    outputs: dict[str, Sha256] = {}
    decisions: list[Decision] = []
    llm_calls: list[LLMCallRecord] = []
    tool_runs: list[ToolRun] = []
    warnings: list[str] = []
    error: str | None = None


class Approval(Frozen):
    approved_by: str
    approved_at: datetime
    output_sha256: Sha256  # binds approval to one exact final.mp4
    note: str | None = None


class Totals(Frozen):
    wall_time_s: float = 0
    llm_cost_usd: float = 0
    agent_cost_usd: float = 0
    input_tokens: int = 0
    output_tokens: int = 0
    render_seconds: float = 0  # wall time spent in ffmpeg/agent renders
    output_duration_s: float | None = None


MANIFEST_SCHEMA_VERSION = 1


class Manifest(BaseModel):
    model_config = ConfigDict(extra="forbid")  # mutable: it is rewritten after every stage
    schema_version: Literal[1] = 1
    run_id: str
    created_at: datetime
    storyforge_version: str
    git_commit: str | None = None
    commercial: bool
    config_sha256: Sha256
    prices_as_of: str | None = None
    components: dict[str, str]  # component id -> licence actually used
    environment: dict[str, str]  # python, ffmpeg, platform, uv.lock hash
    topic: str
    stages: dict[str, StageRecord]
    approval: Approval | None = None
    totals: Totals = Totals()

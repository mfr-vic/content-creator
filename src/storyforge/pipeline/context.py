"""What a stage function receives, and the stage specification type."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING, Any, TypeVar

from pydantic import BaseModel

from storyforge.logging import get_logger
from storyforge.models.common import Decision
from storyforge.models.manifest import LLMCallRecord, Manifest, ToolRun
from storyforge.pipeline.rundir import STAGE_DIRS, RunDir
from storyforge.proc.atomic import atomic_write_json, atomic_write_jsonable
from storyforge.proc.run import ProcResult, capture, run_tool

if TYPE_CHECKING:
    from storyforge.licence.gate import Registry
    from storyforge.llm.client import LLMClient
    from storyforge.principles.library import PrincipleLibrary
    from storyforge.settings import Settings
    from storyforge.tts.base import TTSEngine

M = TypeVar("M", bound=BaseModel)


@dataclass(frozen=True)
class StageSpec:
    name: str
    version: int  # bump by hand when the stage's code changes its output
    fn: Callable[[StageContext], None]
    depends_on: tuple[str, ...] = ()
    config_keys: tuple[str, ...] = ()
    prompts: tuple[str, ...] = ()
    tools: tuple[str, ...] = ()
    model_keys: tuple[str, ...] = ()
    # Files outside the run directory this stage reads (principles, fonts), resolved per run.
    repo_inputs: Callable[[Settings], dict[str, Path]] = field(default=lambda _s: {})
    # Upstream files (stage, filename) whose content enters the key.
    run_inputs: tuple[tuple[str, str], ...] = ()
    # Files directly under the run root (the CLI's input.json and copied sources).
    root_inputs: tuple[str, ...] = ()


class StageFailedError(RuntimeError):
    def __init__(self, stage: str, message: str) -> None:
        self.stage = stage
        super().__init__(f"stage {stage} failed: {message}")


class ApprovalMissingError(RuntimeError):
    """``publish`` without an approval bound to this exact file (CLI exit code 4)."""


class StageContext:
    def __init__(
        self,
        *,
        name: str,
        settings: Settings,
        run: RunDir,
        manifest: Manifest,
        registry: Registry,
        out_dir: Path,
        llm_factory: Callable[[StageContext], LLMClient],
        tts_factory: Callable[[StageContext], TTSEngine],
        tool_versions: Callable[[str], str],
        history: Callable[[], list[Manifest]],
    ) -> None:
        self.name = name
        self.settings = settings
        self.run = run
        self.manifest = manifest
        self.registry = registry
        self.out_dir = out_dir
        self._llm_factory = llm_factory
        self._tts_factory = tts_factory
        self._tool_versions = tool_versions
        self._history = history
        self.decisions: list[Decision] = []
        self.llm_calls: list[LLMCallRecord] = []
        self.tool_runs: list[ToolRun] = []
        self.warnings: list[str] = []
        self.extra: dict[str, Any] = {}
        self.log = get_logger("storyforge").bind(run_id=manifest.run_id, stage=name)
        self._tool_n = 0

    # --- providers ------------------------------------------------------------------------
    @cached_property
    def llm(self) -> LLMClient:
        return self._llm_factory(self)

    @cached_property
    def tts(self) -> TTSEngine:
        return self._tts_factory(self)

    @cached_property
    def principles(self) -> PrincipleLibrary:
        from storyforge.principles.library import PrincipleLibrary  # noqa: PLC0415

        return PrincipleLibrary.load(self.settings.principles_dir)

    def history(self) -> list[Manifest]:
        """Manifests of earlier runs in the same runs directory, newest first."""
        return self._history()

    def spent_usd(self) -> float:
        before = self.manifest.totals.llm_cost_usd + self.manifest.totals.agent_cost_usd
        return before + sum(c.cost_usd or 0 for c in self.llm_calls)

    # --- files ----------------------------------------------------------------------------
    def out(self, name: str) -> Path:
        p = self.out_dir / name
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def final_rel(self, name: str) -> str:
        """Run-relative path ``name`` will have once this stage is committed."""
        return f"{STAGE_DIRS[self.name]}/{name}"

    def input(self, stage: str, name: str) -> Path:
        p = self.run.file(stage, name)
        if not p.exists():
            raise StageFailedError(self.name, f"missing input {STAGE_DIRS[stage]}/{name}")
        return p

    def load(self, stage: str, name: str, model: type[M]) -> M:
        return model.model_validate_json(self.input(stage, name).read_text("utf-8"))

    def load_list(self, stage: str, name: str, model: type[M]) -> list[M]:
        raw = json.loads(self.input(stage, name).read_text("utf-8"))
        return [model.model_validate(x) for x in raw]

    def write(self, name: str, model: BaseModel) -> Path:
        p = self.out(name)
        atomic_write_json(p, model)
        return p

    def write_list(self, name: str, items: Sequence[BaseModel]) -> Path:
        p = self.out(name)
        atomic_write_jsonable(p, [i.model_dump(mode="json") for i in items])
        return p

    def write_obj(self, name: str, obj: Any) -> Path:
        p = self.out(name)
        atomic_write_jsonable(p, obj)
        return p

    def script_path(self) -> Path:
        """The current script: critique's revision if it exists, else the draft."""
        revised = self.run.file("critique", "script.json")
        return revised if revised.exists() else self.input("script", "script.json")

    # --- records --------------------------------------------------------------------------
    def decide(
        self,
        id: str,
        choice: str,
        rationale: str,
        *,
        decided_by: str = "rule",
        alternatives: Sequence[str] = (),
        principle_refs: Sequence[str] = (),
        confidence: float | None = None,
    ) -> Decision:
        d = Decision.model_validate(
            {
                "id": id,
                "stage": self.name,
                "choice": choice,
                "rationale": rationale,
                "alternatives": list(alternatives),
                "principle_refs": list(principle_refs),
                "decided_by": decided_by,
                "confidence": confidence,
            }
        )
        self.decisions.append(d)
        return d

    def warn(self, message: str) -> None:
        self.warnings.append(message)
        self.log.warning("stage.warning", message=message)

    def record_llm(self, rec: LLMCallRecord) -> None:
        self.llm_calls.append(rec)
        self.log.info(
            "llm.call.finished",
            call_id=rec.call_id,
            model=rec.model,
            cost_usd=rec.cost_usd,
            output_tokens=rec.output_tokens,
        )

    def tool(
        self,
        argv: Sequence[str | Path],
        *,
        label: str,
        cwd: Path | None = None,
        timeout_s: float | None = None,
        env: Mapping[str, str] | None = None,
        check: bool = True,
    ) -> ProcResult:
        self._tool_n += 1
        exe = Path(str(argv[0])).stem
        log_path = self.run.logs / f"{self.name}.{exe}.{label}.{self._tool_n}.stderr.log"
        try:
            res = run_tool(
                argv,
                cwd=cwd or self.out_dir,
                log_path=log_path,
                timeout_s=timeout_s or self.settings.tool_timeout_s,
                env=env,
                check=check,
            )
        except Exception as e:
            from storyforge.proc.run import ToolError  # noqa: PLC0415

            if isinstance(e, ToolError):
                self._record_tool(e.result, exe)
            raise
        self._record_tool(res, exe)
        return res

    def _record_tool(self, res: ProcResult, exe: str) -> None:
        self.tool_runs.append(
            ToolRun(
                argv=res.argv,
                cwd=str(self.out_dir),
                exit_code=res.returncode,
                timed_out=res.timed_out,
                duration_s=round(res.duration_s, 3),
                log_path=self.run.rel(res.log_path),
                tool_version=self.tool_version(exe),
            )
        )
        self.log.info(
            "tool.run.finished",
            tool=exe,
            exit_code=res.returncode,
            duration_s=round(res.duration_s, 3),
        )

    def tool_version(self, name: str) -> str:
        return self._tool_versions(name)

    def probe(self, path: Path) -> dict[str, Any]:
        from storyforge.media.ffprobe import probe  # noqa: PLC0415

        return probe(path)

    def capture(self, argv: Sequence[str | Path]) -> str:
        return capture(argv)

"""The hand-written orchestrator (spec section 6).

An ordered list of nine stages, each cached by a SHA-256 key over canonical inputs. The
manifest is the only state store. Each stage writes into ``NN_stage.tmp-<pid>/``, which is
moved into place with ``os.replace`` once the stage succeeds, and the manifest is then
rewritten atomically: a crash leaves the old complete stage or nothing.
"""

from __future__ import annotations

import os
import platform
import shutil
import sys
import time
from collections.abc import Iterable
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

from filelock import FileLock, Timeout

from storyforge import __version__
from storyforge.licence.gate import Registry, check_assets, check_config
from storyforge.llm.prices import prices_as_of
from storyforge.logging import attach_stage_file, get_logger
from storyforge.models.common import Shot
from storyforge.models.manifest import Manifest, StageRecord, Totals
from storyforge.pipeline.cache import hash_inputs, stage_cache_key
from storyforge.pipeline.context import StageContext, StageFailedError, StageSpec
from storyforge.pipeline.hashing import canonical_json, sha256_bytes, sha256_file
from storyforge.pipeline.manifest_io import load_manifest, save_manifest
from storyforge.pipeline.rundir import STAGE_DIRS, RunDir, new_run_id
from storyforge.proc.atomic import atomic_write_yaml
from storyforge.proc.run import ToolMissingError, capture
from storyforge.settings import Settings

STAGE_ORDER = list(STAGE_DIRS)
log = get_logger("storyforge")


class RunLockedError(RuntimeError):
    pass


def stage_specs() -> dict[str, StageSpec]:
    from storyforge.stages import STAGES  # noqa: PLC0415

    return {s.name: s for s in STAGES}


@lru_cache(maxsize=32)
def _tool_version(name: str) -> str:
    flag = "-version" if name in ("ffmpeg", "ffprobe") else "--version"
    try:
        out = capture([name, flag], timeout_s=15)
    except (ToolMissingError, OSError, Exception):
        return "missing"
    return out.strip().splitlines()[0] if out.strip() else "unknown"


def environment() -> dict[str, str]:
    env = {
        "python": platform.python_version(),
        "platform": f"{sys.platform}-{platform.machine()}",
        "storyforge": __version__,
        "ffmpeg": _tool_version("ffmpeg"),
    }
    lock = Path("uv.lock")
    if lock.exists():
        env["uv_lock_sha256"] = sha256_file(lock)
    return env


def git_commit() -> str | None:
    try:
        return capture(["git", "rev-parse", "HEAD"], timeout_s=5).strip() or None
    except Exception:
        return None


class Pipeline:
    def __init__(self, settings: Settings, run: RunDir, manifest: Manifest) -> None:
        self.settings = settings
        self.run = run
        self.manifest = manifest
        self.registry = Registry.load(settings.components_file)
        self.specs = stage_specs()

    # --- construction ---------------------------------------------------------------------
    @classmethod
    def create(cls, settings: Settings, topic: str, run_id: str | None = None) -> Pipeline:
        rid = run_id or new_run_id(topic)
        run = RunDir(settings.runs_dir / rid)
        if run.manifest.exists():
            return cls.open(settings, rid)
        run.root.mkdir(parents=True, exist_ok=True)
        snap = settings.snapshot()
        atomic_write_yaml(run.snapshot, snap)
        registry = Registry.load(settings.components_file)
        gate = check_config(settings, registry, commercial=settings.commercial)
        manifest = Manifest(
            run_id=rid,
            created_at=datetime.now(UTC),
            storyforge_version=__version__,
            git_commit=git_commit(),
            commercial=settings.commercial,
            config_sha256=sha256_bytes(canonical_json(snap)),
            prices_as_of=prices_as_of(),
            components=gate.components,
            environment=environment(),
            topic=topic,
            stages={n: StageRecord(name=n, status="pending") for n in STAGE_ORDER},
        )
        save_manifest(run.manifest, manifest)
        return cls(settings, run, manifest)

    @classmethod
    def open(cls, settings: Settings, run_id: str) -> Pipeline:
        run = RunDir(settings.runs_dir / run_id)
        if not run.manifest.exists():
            raise FileNotFoundError(f"no run {run_id!r} under {settings.runs_dir}")
        return cls(settings, run, load_manifest(run.manifest))

    # --- gate -----------------------------------------------------------------------------
    def gate(self, *, include_assets: bool = False) -> None:
        res = check_config(self.settings, self.registry, commercial=self.manifest.commercial)
        if include_assets:
            shots_file = self.run.file("visuals", "shots.json")
            if shots_file.exists():
                import json  # noqa: PLC0415

                shots = [Shot.model_validate(s) for s in json.loads(shots_file.read_text("utf-8"))]
                assets = [s.asset for s in shots if s.asset is not None]
                ares = check_assets(assets, self.registry, commercial=self.manifest.commercial)
                res.errors += ares.errors
                res.warnings += ares.warnings
        for w in res.warnings:
            log.warning("licence.gate.warning", message=w)
        if res.errors:
            log.error("licence.gate.refused", errors=res.errors)
        res.raise_if_refused()

    # --- history (variation budget, similarity) -------------------------------------------
    def history(self) -> list[Manifest]:
        out: list[Manifest] = []
        root = self.settings.runs_dir
        if not root.exists():
            return out
        for d in sorted(root.iterdir(), reverse=True):
            mf = d / "manifest.json"
            if d.name == self.manifest.run_id or not mf.exists():
                continue
            try:
                out.append(load_manifest(mf))
            except Exception:  # noqa: S112 - a broken old run must not block a new one
                continue
        return out

    # --- keys -----------------------------------------------------------------------------
    def _inputs(self, spec: StageSpec) -> dict[str, str]:
        files = dict(spec.repo_inputs(self.settings))
        for stage, name in spec.run_inputs:
            files[f"{STAGE_DIRS[stage]}/{name}"] = self.run.file(stage, name)
        for name in spec.root_inputs:
            files[name] = self.run.root / name
        return hash_inputs(files)

    def cache_key(self, spec: StageSpec) -> str:
        from storyforge.llm.prompts import PromptLibrary  # noqa: PLC0415

        lib = PromptLibrary(self.settings.prompts_dir)
        prompts: dict[str, str] = {}
        for pid in spec.prompts:
            p = lib.get(pid)
            prompts[pid] = p.template_sha256
            sys_id = p.meta.get("system")
            if sys_id:
                prompts[str(sys_id)] = lib.get(str(sys_id)).template_sha256
        models = [str(self.settings.slice([k])[k]) for k in spec.model_keys]
        upstream = [
            {
                "stage": d,
                "key": self.manifest.stages[d].cache_key,
                "outputs": dict(sorted(self.manifest.stages[d].outputs.items())),
            }
            for d in spec.depends_on
        ]
        return stage_cache_key(
            stage=spec.name,
            code_version=spec.version,
            inputs=self._inputs(spec),
            config=self.settings.slice(list(spec.config_keys))
            | {
                "commercial": self.manifest.commercial,
                # publish reruns when the approval changes
                "approval": (
                    self.manifest.approval.output_sha256
                    if spec.name == "publish" and self.manifest.approval
                    else None
                ),
            },
            prompts=prompts,
            model=",".join(models) or None,
            tools={t: _tool_version(t) for t in spec.tools},
            upstream=upstream,
        )

    def _outputs_intact(self, rec: StageRecord) -> bool:
        stage_dir = self.run.stage(rec.name)
        for rel, digest in rec.outputs.items():
            p = stage_dir / rel
            if not p.exists() or sha256_file(p) != digest:
                return False
        return bool(rec.outputs) or stage_dir.exists()

    # --- execution ------------------------------------------------------------------------
    def plan(self, until: str, only: str | None) -> list[str]:
        if only:
            return [only]
        return STAGE_ORDER[: STAGE_ORDER.index(until) + 1]

    def run_stages(
        self, *, until: str = "assemble", only: str | None = None, force: Iterable[str] = ()
    ) -> Manifest:
        lock = FileLock(str(self.run.lock), timeout=0)
        try:
            lock.acquire()
        except Timeout as e:
            raise RunLockedError(f"run {self.manifest.run_id} is held by another process") from e
        try:
            forced = set(force)
            self.gate()  # at CLI start
            for name in self.plan(until, only):
                self._run_one(self.specs[name], forced=name in forced)
            return self.manifest
        finally:
            attach_stage_file(None)
            lock.release()

    def _run_one(self, spec: StageSpec, *, forced: bool) -> None:
        for dep in spec.depends_on:
            if self.manifest.stages[dep].status not in ("succeeded", "cached"):
                raise StageFailedError(spec.name, f"upstream stage {dep} has not succeeded")
        if spec.name in ("assemble", "publish"):
            self.gate(include_assets=True)  # again before assemble and before publish
        key = self.cache_key(spec)
        rec = self.manifest.stages[spec.name]
        attach_stage_file(self.run.logs / f"{spec.name}.jsonl")
        slog = log.bind(run_id=self.manifest.run_id, stage=spec.name)
        if (
            not forced
            and rec.status in ("succeeded", "cached")
            and rec.cache_key == key
            and self._outputs_intact(rec)
        ):
            self._set(rec.model_copy(update={"status": "cached"}))
            slog.info("stage.cached", cache_key=key[:12])
            return

        started = datetime.now(UTC)
        t0 = time.monotonic()
        self._set(
            StageRecord(
                name=spec.name,
                status="running",
                cache_key=key,
                started_at=started,
                attempts=rec.attempts + 1,
            )
        )
        slog.info("stage.started", cache_key=key[:12])
        final_dir = self.run.stage(spec.name)
        tmp = final_dir.with_name(f"{final_dir.name}.tmp-{os.getpid()}")
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        ctx = self._context(spec.name, tmp)
        failed_dir = final_dir.with_name(f"{final_dir.name}.failed")
        shutil.rmtree(failed_dir, ignore_errors=True)
        try:
            spec.fn(ctx)
        except BaseException as e:
            # Keep what the stage wrote (e.g. verify's report) for inspection; never cached.
            try:
                os.replace(tmp, failed_dir)
            except OSError:
                shutil.rmtree(tmp, ignore_errors=True)
            msg = str(e).strip() or type(e).__name__
            self._finish(ctx, spec.name, key, started, t0, rec.attempts + 1, "failed", {}, msg)
            slog.error("stage.failed", error=msg)
            if isinstance(e, StageFailedError | KeyboardInterrupt):
                raise
            if isinstance(e, Exception) and not _passthrough(e):
                raise StageFailedError(spec.name, msg) from e
            raise
        if final_dir.exists():
            shutil.rmtree(final_dir)
        os.replace(tmp, final_dir)
        outputs = {
            p.relative_to(final_dir).as_posix(): sha256_file(p)
            for p in sorted(final_dir.rglob("*"))
            if p.is_file()
        }
        self._finish(ctx, spec.name, key, started, t0, rec.attempts + 1, "succeeded", outputs, None)
        slog.info("stage.succeeded", outputs=len(outputs))

    def _context(self, name: str, out_dir: Path) -> StageContext:
        from storyforge.llm.factory import make_llm_client  # noqa: PLC0415
        from storyforge.tts.factory import make_tts  # noqa: PLC0415

        return StageContext(
            name=name,
            settings=self.settings,
            run=self.run,
            manifest=self.manifest,
            registry=self.registry,
            out_dir=out_dir,
            llm_factory=make_llm_client,
            tts_factory=make_tts,
            tool_versions=_tool_version,
            history=self.history,
        )

    def _finish(
        self,
        ctx: StageContext,
        name: str,
        key: str,
        started: datetime,
        t0: float,
        attempts: int,
        status: str,
        outputs: dict[str, str],
        error: str | None,
    ) -> None:
        rec = StageRecord.model_validate(
            {
                "name": name,
                "status": status,
                "cache_key": key,
                "started_at": started,
                "finished_at": datetime.now(UTC),
                "duration_s": round(time.monotonic() - t0, 3),
                "attempts": attempts,
                "inputs": self._safe_inputs(name),
                "outputs": outputs,
                "decisions": ctx.decisions,
                "llm_calls": ctx.llm_calls,
                "tool_runs": ctx.tool_runs,
                "warnings": ctx.warnings,
                "error": error,
            }
        )
        if "output_duration_s" in ctx.extra:
            self.manifest.totals = self.manifest.totals.model_copy(
                update={"output_duration_s": ctx.extra["output_duration_s"]}
            )
        if "agent_cost_usd" in ctx.extra:
            self.manifest.totals = self.manifest.totals.model_copy(
                update={
                    "agent_cost_usd": self.manifest.totals.agent_cost_usd
                    + float(ctx.extra["agent_cost_usd"])
                }
            )
        self._set(rec)

    def _safe_inputs(self, name: str) -> dict[str, str]:
        try:
            return self._inputs(self.specs[name])
        except OSError:
            return {}

    def _set(self, rec: StageRecord) -> None:
        self.manifest.stages[rec.name] = rec
        self.manifest.totals = self._totals()
        save_manifest(self.run.manifest, self.manifest)

    def _totals(self) -> Totals:
        stages = self.manifest.stages.values()
        calls = [c for s in stages for c in s.llm_calls]
        return Totals(
            wall_time_s=round(sum(s.duration_s or 0 for s in stages if s.status != "cached"), 3),
            llm_cost_usd=round(sum(c.cost_usd or 0 for c in calls), 6),
            agent_cost_usd=self.manifest.totals.agent_cost_usd,
            input_tokens=sum(
                c.input_tokens + c.cache_creation_input_tokens + c.cache_read_input_tokens
                for c in calls
            ),
            output_tokens=sum(c.output_tokens for c in calls),
            render_seconds=round(sum(t.duration_s for s in stages for t in s.tool_runs), 3),
            output_duration_s=self.manifest.totals.output_duration_s,
        )


def _passthrough(e: Exception) -> bool:
    """Exceptions the CLI maps to their own exit codes keep their type."""
    from storyforge.licence.gate import GateRefusedError  # noqa: PLC0415
    from storyforge.pipeline.context import ApprovalMissingError  # noqa: PLC0415

    return isinstance(e, GateRefusedError | ApprovalMissingError | ToolMissingError)

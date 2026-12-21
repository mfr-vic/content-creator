"""``storyforge`` command line (spec section 6).

Exit codes: 0 success, 1 stage failure, 2 usage error, 3 licence gate refused,
4 approval missing, 5 external tool missing.
"""

from __future__ import annotations

import getpass
import json
import os
import shutil
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Any

import typer
import yaml

from storyforge import __version__

EXIT_OK, EXIT_STAGE, EXIT_USAGE, EXIT_GATE, EXIT_APPROVAL, EXIT_TOOL = 0, 1, 2, 3, 4, 5

app = typer.Typer(
    no_args_is_help=True,
    add_completion=False,
    help="Storyforge: topic in, vertical video and manifest out.",
)
stage_app = typer.Typer(no_args_is_help=True, help="Run one stage of an existing run.")
app.add_typer(stage_app, name="stage")


class Stage(StrEnum):
    prepare = "prepare"
    ideate = "ideate"
    script = "script"
    critique = "critique"
    voice = "voice"
    visuals = "visuals"
    verify = "verify"
    assemble = "assemble"
    publish = "publish"


def _echo_err(msg: str) -> None:
    typer.echo(msg, err=True)


def _settings(ctx: typer.Context, **overrides: Any) -> Any:
    from storyforge.settings import load_settings  # noqa: PLC0415

    obj = ctx.obj or {}
    extra = {k: v for k, v in overrides.items() if v is not None}
    if obj.get("llm"):
        extra["llm"] = {"provider": obj["llm"]}
    if obj.get("tts"):
        extra["tts"] = {"engine": obj["tts"]}
    return load_settings(obj.get("config"), **extra)


def _guard(fn: Callable[[], Any]) -> Any:
    """Run ``fn`` and map known failures to the documented exit codes."""
    from storyforge.licence.gate import GateRefusedError  # noqa: PLC0415
    from storyforge.llm.base import BudgetExceededError, LLMOutputError  # noqa: PLC0415
    from storyforge.pipeline.context import (  # noqa: PLC0415
        ApprovalMissingError,
        StageFailedError,
    )
    from storyforge.pipeline.dag import RunLockedError  # noqa: PLC0415
    from storyforge.proc.run import ToolMissingError  # noqa: PLC0415

    try:
        return fn()
    except GateRefusedError as e:
        _echo_err("licence gate refused:")
        for err in e.result.errors:
            _echo_err(f"  - {err}")
        raise typer.Exit(EXIT_GATE) from e
    except ApprovalMissingError as e:
        _echo_err(f"approval missing: {e}")
        raise typer.Exit(EXIT_APPROVAL) from e
    except ToolMissingError as e:
        _echo_err(f"external tool missing: {e}")
        raise typer.Exit(EXIT_TOOL) from e
    except (StageFailedError, BudgetExceededError, LLMOutputError, RunLockedError) as e:
        _echo_err(f"failed: {e}")
        raise typer.Exit(EXIT_STAGE) from e
    except FileNotFoundError as e:
        _echo_err(str(e))
        raise typer.Exit(EXIT_USAGE) from e


def _write_inputs(root: Path, topic: str, sources: list[Path]) -> str:
    """Copy the brief file and sources under ``inputs/`` and write ``input.json``."""
    from storyforge.models.common import Brief  # noqa: PLC0415
    from storyforge.proc.atomic import atomic_write_jsonable  # noqa: PLC0415

    inputs = root / "inputs"
    inputs.mkdir(parents=True, exist_ok=True)
    data: dict[str, Any] = {"topic": topic, "brief_file": None, "sources": []}
    p = Path(topic)
    if p.suffix.lower() in (".json", ".yaml", ".yml") and p.is_file():
        raw = yaml.safe_load(p.read_text("utf-8"))  # YAML is a superset of JSON
        brief = Brief.model_validate(raw)
        (inputs / "brief.json").write_text(brief.model_dump_json(indent=2), encoding="utf-8")
        data["topic"] = brief.topic
        data["brief_file"] = "inputs/brief.json"
    for i, src in enumerate(sources):
        if not src.is_file():
            raise typer.BadParameter(f"source {src} is not a file")
        dest = inputs / f"source-{i + 1:02d}{src.suffix.lower() or '.txt'}"
        shutil.copyfile(src, dest)
        data["sources"].append(dest.relative_to(root).as_posix())
    atomic_write_jsonable(root / "input.json", data)
    return str(data["topic"])


@app.callback()
def main(
    ctx: typer.Context,
    config: Annotated[
        Path | None,
        typer.Option(
            "--config", "-c", dir_okay=False, help="YAML config (default config/storyforge.yaml)"
        ),
    ] = None,
    verbose: Annotated[int, typer.Option("--verbose", "-v", count=True)] = 0,
    llm: Annotated[
        str | None,
        typer.Option("--llm", help="Override llm.provider (anthropic, fake, fixture, ollama)"),
    ] = None,
    tts: Annotated[str | None, typer.Option("--tts", help="Override tts.engine")] = None,
) -> None:
    from storyforge.logging import configure_logging  # noqa: PLC0415

    if config is not None and not config.is_file():
        raise typer.BadParameter(f"config file {config} does not exist")
    configure_logging(verbose)
    ctx.obj = {"config": config, "verbose": verbose, "llm": llm, "tts": tts}


@app.command()
def version() -> None:
    """Print the version."""
    typer.echo(__version__)


@app.command()
def run(
    ctx: typer.Context,
    topic: Annotated[str, typer.Argument(help="Topic, or path to a brief file (.json/.yaml)")],
    until: Annotated[Stage, typer.Option(help="Stop after this stage")] = Stage.assemble,
    run_id: Annotated[str | None, typer.Option("--run", help="Reuse or name the run id")] = None,
    commercial: Annotated[bool | None, typer.Option("--commercial/--non-commercial")] = None,
    force: Annotated[
        list[Stage] | None, typer.Option("--force", help="Ignore the cache for these stages")
    ] = None,
    source: Annotated[
        list[Path] | None, typer.Option("--source", help="Research file (repeatable)")
    ] = None,
) -> None:
    """Create a run and execute stages up to ``--until``."""
    from storyforge.pipeline.dag import Pipeline  # noqa: PLC0415

    settings = _settings(ctx, commercial=commercial)

    def go() -> None:
        pipe = Pipeline.create(
            settings, topic if not Path(topic).is_file() else Path(topic).stem, run_id
        )
        if not (pipe.run.root / "input.json").exists():
            real_topic = _write_inputs(pipe.run.root, topic, list(source or []))
            pipe.manifest.topic = real_topic
        typer.echo(f"run {pipe.manifest.run_id}")
        pipe.run_stages(until=until.value, force=[f.value for f in force or []])
        _print_report(pipe.manifest)

    _guard(go)


@app.command()
def resume(
    ctx: typer.Context,
    run_id: Annotated[str, typer.Argument()],
    until: Annotated[Stage, typer.Option()] = Stage.assemble,
    force: Annotated[list[Stage] | None, typer.Option("--force")] = None,
) -> None:
    """Continue an existing run; cached stages are skipped."""
    from storyforge.pipeline.dag import Pipeline  # noqa: PLC0415

    settings = _settings(ctx)

    def go() -> None:
        pipe = Pipeline.open(settings, run_id)
        pipe.run_stages(until=until.value, force=[f.value for f in force or []])
        _print_report(pipe.manifest)

    _guard(go)


def _make_stage_command(stage: Stage) -> Callable[..., None]:
    def command(
        ctx: typer.Context,
        run_id: Annotated[str, typer.Argument()],
        force: Annotated[bool, typer.Option("--force", help="Ignore the cache")] = False,
    ) -> None:
        from storyforge.pipeline.dag import Pipeline  # noqa: PLC0415

        settings = _settings(ctx)

        def go() -> None:
            pipe = Pipeline.open(settings, run_id)
            pipe.run_stages(only=stage.value, force=[stage.value] if force else [])
            _print_report(pipe.manifest)

        _guard(go)

    command.__doc__ = f"Run only the {stage.value} stage of RUN_ID."
    return command


for _stage in Stage:
    stage_app.command(_stage.value)(_make_stage_command(_stage))


@app.command()
def approve(
    ctx: typer.Context,
    run_id: Annotated[str, typer.Argument()],
    by: Annotated[str | None, typer.Option(help="Approver name (default: OS user)")] = None,
    note: Annotated[str | None, typer.Option(help="What you checked or changed")] = None,
    yes: Annotated[bool, typer.Option("--yes", "-y", help="Do not ask for confirmation")] = False,
) -> None:
    """Review a finished run and bind an approval to its exact final.mp4."""
    from filelock import FileLock, Timeout  # noqa: PLC0415

    from storyforge.models.manifest import Approval  # noqa: PLC0415
    from storyforge.pipeline.hashing import sha256_file  # noqa: PLC0415
    from storyforge.pipeline.manifest_io import load_manifest, save_manifest  # noqa: PLC0415
    from storyforge.pipeline.rundir import RunDir  # noqa: PLC0415

    settings = _settings(ctx)
    run = RunDir(settings.runs_dir / run_id)
    if not run.manifest.exists():
        _echo_err(f"no run {run_id!r} under {settings.runs_dir}")
        raise typer.Exit(EXIT_USAGE)
    final = run.file("assemble", "final.mp4")
    if not final.exists():
        _echo_err("final.mp4 does not exist yet: run the pipeline until assemble first")
        raise typer.Exit(EXIT_STAGE)
    manifest = load_manifest(run.manifest)
    _print_review(run.root, manifest, final, settings)
    if not yes and not typer.confirm("Approve this exact file for publishing?"):
        raise typer.Exit(EXIT_APPROVAL)
    lock = FileLock(str(run.lock), timeout=0)
    try:
        with lock:
            manifest = load_manifest(run.manifest)
            manifest.approval = Approval(
                approved_by=by or getpass.getuser(),
                approved_at=datetime.now(UTC),
                output_sha256=sha256_file(final),
                note=note,
            )
            save_manifest(run.manifest, manifest)
    except Timeout as e:
        _echo_err("the run is locked by another process")
        raise typer.Exit(EXIT_STAGE) from e
    typer.echo(f"approved {final} ({manifest.approval.output_sha256[:12]})")


def _print_review(root: Path, manifest: Any, final: Path, settings: Any) -> None:
    from storyforge.models.common import Shot  # noqa: PLC0415
    from storyforge.publish.disclosure import disclosure  # noqa: PLC0415

    typer.echo(f"video:   {final}")
    credits = root / "05_visuals" / "credits.json"
    if credits.exists():
        for a in json.loads(credits.read_text("utf-8")).get("assets", []):
            typer.echo(
                f"source:  {a.get('provider')} {a.get('source_page_url')} ({a.get('license_name')})"
            )
    for name, rec in manifest.stages.items():
        for w in rec.warnings:
            typer.echo(f"warning: [{name}] {w}")
    for rec in manifest.stages.values():
        for d in rec.decisions:
            typer.echo(f"decided: {d.id} = {d.choice} ({d.decided_by})")
    shots_file = root / "05_visuals" / "shots.json"
    shots = (
        [Shot.model_validate(s) for s in json.loads(shots_file.read_text("utf-8"))]
        if shots_file.exists()
        else []
    )
    disc = disclosure(settings, shots)
    for platform, how in disc["platforms"].items():
        if how["how"] == "manual" and platform in settings.publish.platforms:
            typer.echo(f"manual:  {platform}: {how['step']}")
    typer.echo(f"AI disclosure flag: {disc['contains_synthetic_media']}")


def _print_report(manifest: Any) -> None:
    typer.echo(f"{'stage':<10} {'status':<10} {'time s':>8} {'tokens':>9} {'cost $':>9}")
    for name, rec in manifest.stages.items():
        tokens = sum(c.input_tokens + c.output_tokens for c in rec.llm_calls)
        cost = sum(c.cost_usd or 0 for c in rec.llm_calls)
        dur = f"{rec.duration_s:.1f}" if rec.duration_s is not None else "-"
        typer.echo(f"{name:<10} {rec.status:<10} {dur:>8} {tokens:>9} {cost:>9.4f}")
        if rec.error:
            typer.echo(f"  error: {rec.error}")
    t = manifest.totals
    typer.echo(
        f"total: llm ${t.llm_cost_usd:.4f}, agents ${t.agent_cost_usd:.2f}, "
        f"output {t.output_duration_s or '-'} s"
    )


@app.command()
def report(ctx: typer.Context, run_id: Annotated[str, typer.Argument()]) -> None:
    """Print stage, status, duration, tokens, cost and cache hits from the manifest."""
    from storyforge.pipeline.manifest_io import load_manifest  # noqa: PLC0415

    settings = _settings(ctx)
    mf = settings.runs_dir / run_id / "manifest.json"
    if not mf.exists():
        _echo_err(f"no run {run_id!r}")
        raise typer.Exit(EXIT_USAGE)
    _print_report(load_manifest(mf))


SCHEMA_MODELS = {
    "brief": "storyforge.models.common:Brief",
    "idea": "storyforge.models.common:Idea",
    "beat_sheet": "storyforge.models.common:BeatSheet",
    "script": "storyforge.models.common:Script",
    "word_timing": "storyforge.models.common:WordTiming",
    "shot": "storyforge.models.common:Shot",
    "chosen": "storyforge.models.creative:Chosen",
    "ideas": "storyforge.models.creative:Ideas",
    "critique_report": "storyforge.models.creative:CritiqueReport",
    "verify_report": "storyforge.models.creative:VerifyReport",
    "manifest": "storyforge.models.manifest:Manifest",
    "settings": "storyforge.settings:Settings",
}


def _schemas() -> dict[str, str]:
    import importlib  # noqa: PLC0415
    from pathlib import PurePath  # noqa: PLC0415

    from pydantic.json_schema import GenerateJsonSchema  # noqa: PLC0415

    class PosixDefaults(GenerateJsonSchema):
        """Write path defaults with / so the schemas are the same on every OS."""

        def encode_default(self, dft: Any) -> Any:
            return dft.as_posix() if isinstance(dft, PurePath) else super().encode_default(dft)

    out = {}
    for name, ref in SCHEMA_MODELS.items():
        mod, _, cls = ref.partition(":")
        model = getattr(importlib.import_module(mod), cls)
        out[f"{name}.schema.json"] = (
            json.dumps(
                model.model_json_schema(schema_generator=PosixDefaults), indent=2, sort_keys=True
            )
            + "\n"
        )
    return out


@app.command("schema")
def export_schema(
    out: Annotated[Path, typer.Option(help="Output folder")] = Path("schemas"),
    check: Annotated[bool, typer.Option("--check", help="Fail if committed schemas drift")] = False,
) -> None:
    """Export JSON Schemas of the data models (committed; CI checks for drift)."""
    schemas = _schemas()
    if check:
        drift = [
            n
            for n, text in schemas.items()
            if not (out / n).exists() or (out / n).read_text("utf-8") != text
        ]
        if drift:
            _echo_err(f"schema drift: {drift}; run `storyforge schema` and commit")
            raise typer.Exit(EXIT_STAGE)
        typer.echo("schemas up to date")
        return
    out.mkdir(parents=True, exist_ok=True)
    for n, text in schemas.items():
        (out / n).write_text(text, encoding="utf-8", newline="\n")
    typer.echo(f"wrote {len(schemas)} schemas to {out}")


@app.command()
def doctor(ctx: typer.Context) -> None:
    """Check ffmpeg, ffprobe, espeak-ng, node, API key presence and the licence gate."""
    from storyforge.licence.gate import Registry, check_config  # noqa: PLC0415

    settings = _settings(ctx)
    ok = True
    for exe, needed in (
        ("ffmpeg", True),
        ("ffprobe", True),
        ("espeak-ng", False),
        ("node", False),
        ("claude", False),
    ):
        found = shutil.which(exe)
        mark = "ok" if found else ("MISSING" if needed else "absent (optional)")
        ok &= bool(found) or not needed
        typer.echo(f"{exe:<12} {mark}")
    for label, val in (
        ("ANTHROPIC_API_KEY", settings.anthropic_api_key),
        ("PEXELS_API_KEY", settings.pexels_api_key),
        ("PIXABAY_API_KEY", settings.pixabay_api_key),
    ):
        typer.echo(f"{label:<18} {'set' if val is not None else 'not set'}")
    try:
        import kokoro  # noqa: F401, PLC0415

        typer.echo("kokoro       installed")
    except ImportError:
        typer.echo("kokoro       not installed (uv sync --extra tts-kokoro)")
    res = check_config(
        settings, Registry.load(settings.components_file), commercial=settings.commercial
    )
    typer.echo(
        f"licence gate ({'commercial' if settings.commercial else 'non-commercial'}): "
        + ("pass" if not res.errors else "REFUSED")
    )
    for e in res.errors:
        typer.echo(f"  - {e}")
    for w in res.warnings:
        typer.echo(f"  ~ {w}")
    if res.errors:
        raise typer.Exit(EXIT_GATE)
    if not ok:
        raise typer.Exit(EXIT_TOOL)


@app.command()
def metrics(
    ctx: typer.Context,
    run_id: Annotated[str, typer.Argument()],
    platform: Annotated[str, typer.Option(help="youtube, tiktok or instagram")] = "youtube",
    video_id: Annotated[str | None, typer.Option(help="Platform video id")] = None,
    value: Annotated[
        list[str] | None, typer.Option("--set", help="field=value, repeatable")
    ] = None,
    pull: Annotated[bool, typer.Option(help="Pull YouTube retention by API")] = False,
) -> None:
    """Append one record to the run's metrics.jsonl (manual values or a YouTube pull)."""
    from storyforge.pipeline.manifest_io import load_manifest  # noqa: PLC0415
    from storyforge.publish import metrics as m  # noqa: PLC0415

    settings = _settings(ctx)
    root = settings.runs_dir / run_id
    if not (root / "manifest.json").exists():
        _echo_err(f"no run {run_id!r}")
        raise typer.Exit(EXIT_USAGE)
    manifest = load_manifest(root / "manifest.json")
    state_file = root / "publish.state.json"
    state = json.loads(state_file.read_text("utf-8")) if state_file.exists() else {}
    vid = video_id or (state.get(platform) or {}).get("platform_video_id")
    published = (state.get(platform) or {}).get("at")
    values: dict[str, Any] = {}
    for item in value or []:
        k, _, v = item.partition("=")
        try:
            values[k.strip()] = json.loads(v)
        except json.JSONDecodeError:
            values[k.strip()] = v
    if pull:
        if platform != "youtube" or not vid:
            _echo_err("--pull needs a YouTube video id (from publish or --video-id)")
            raise typer.Exit(EXIT_USAGE)
        from storyforge.publish.youtube import credentials  # noqa: PLC0415

        start = datetime.fromisoformat(published) if published else manifest.created_at
        values |= m.youtube_retention(
            credentials(settings.publish.oauth_client_file),
            vid,
            start.date().isoformat(),
            datetime.now(UTC).date().isoformat(),
        )
    rec = m.record(
        root,
        manifest,
        platform,
        vid,
        datetime.fromisoformat(published) if published else None,
        values,
    )
    m.append(root / "metrics.jsonl", rec)
    typer.echo(json.dumps(rec, indent=2))


def entry() -> None:  # pragma: no cover
    try:
        app()
    except KeyboardInterrupt:
        sys.exit(130)


if __name__ == "__main__":  # pragma: no cover
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    entry()

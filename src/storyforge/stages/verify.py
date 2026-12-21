"""Stage 6: verify. Stop the run before the final encode if a component is wrong.

Checks follow spec 7, stage 6. Labels say how much weight a check carries: facts and rules
block; proposed thresholds, lore and third-party figures warn unless stated otherwise.
"""

from __future__ import annotations

import itertools
import shutil

from storyforge.licence.gate import Registry, check_assets
from storyforge.media import ffmpeg as ff
from storyforge.media.ass import caption_band, caption_inside_safe_zone
from storyforge.media.ffprobe import info
from storyforge.media.loudness import parse_ebur128_summary
from storyforge.models.common import BeatSheet, Script, Shot, WordTiming
from storyforge.models.creative import VerifyCheck, VerifyReport
from storyforge.pipeline.context import StageContext, StageFailedError
from storyforge.pipeline.rundir import STAGE_DIRS
from storyforge.principles.novelty import HashingEmbedder, cosine
from storyforge.principles.text import lower_words


def _need(exe: str) -> None:
    if shutil.which(exe) is None:
        from storyforge.proc.run import ToolMissingError  # noqa: PLC0415

        raise ToolMissingError(f"{exe} is not on PATH")


def check_sources(ctx: StageContext, shots: list[Shot]) -> VerifyCheck:
    problems, seen = [], 0
    for sh in shots:
        if sh.asset is None:
            continue
        seen += 1
        path = ctx.run.root / sh.asset.path
        if not path.exists():
            problems.append(f"{sh.id}: {sh.asset.path} is missing")
            continue
        mi = info(ctx.probe(path))
        if not mi.width or not mi.height:
            problems.append(f"{sh.id}: no video or image stream")
        elif sh.kind in ("stock_video", "gameplay") and mi.duration + 1e-3 < (
            sh.source_in_s + sh.end_s - sh.start_s
        ):
            problems.append(f"{sh.id}: source is {mi.duration:.2f}s, too short")
    return VerifyCheck(
        id="clip.format",
        label="fact",
        blocking=True,
        status="fail" if problems else ("pass" if seen else "skipped"),
        detail="; ".join(problems) or f"{seen} source file(s) parsed by ffprobe",
    )


def check_voice_format(ctx: StageContext) -> VerifyCheck:
    mi = info(ctx.probe(ctx.input("voice", "voice.wav")))
    ok = mi.sample_rate == 48000 and mi.acodec == "pcm_s16le"
    return VerifyCheck(
        id="voice.format",
        label="fact",
        blocking=True,
        status="pass" if ok else "fail",
        detail=f"{mi.acodec} {mi.sample_rate} Hz",
    )


def check_loudness(ctx: StageContext) -> VerifyCheck:
    a = ctx.settings.audio
    res = ctx.tool(ff.ebur128(ctx.input("voice", "voice.wav")), label="ebur128")
    summary = parse_ebur128_summary(res.log_path.read_text("utf-8", errors="replace"))
    off = abs(summary.integrated_lufs - a.target_lufs)
    return VerifyCheck(
        id="voice.loudness",
        label="proposed",
        blocking=True,
        status="pass" if off <= a.tolerance_lu else "fail",
        detail=f"{summary.integrated_lufs:.1f} LUFS against {a.target_lufs} ±{a.tolerance_lu} LU",
    )


def check_contiguity(
    ctx: StageContext, shots: list[Shot], timings: list[WordTiming]
) -> VerifyCheck:
    """The word a stock visual was searched for is spoken while (±0.5 s) its shot is on."""
    tol = ctx.settings.verify.contiguity_s
    misses, checked = [], 0
    for sh in shots:
        if not sh.query or sh.kind not in ("stock_video", "stock_image"):
            continue
        q = set(lower_words(sh.query))
        hits = [t for t in timings if t.line_id in sh.line_ids and set(lower_words(t.word)) & q]
        if not hits:
            continue  # query came from visual_intent; nothing spoken to compare against
        checked += 1
        t = hits[0]
        if not (sh.start_s - tol <= t.start_s <= sh.end_s + tol):
            misses.append(f"{sh.id}: {t.word!r} at {t.start_s:.2f}s")
    return VerifyCheck(
        id="mm.temporal_contiguity",
        label="proposed",
        blocking=False,
        status="warn" if misses else ("pass" if checked else "skipped"),
        detail="; ".join(misses) or f"{checked} shot(s) checked",
    )


def check_captions(ctx: StageContext) -> VerifyCheck:
    c, z = ctx.settings.captions, ctx.settings.safe_zone
    top, bottom = caption_band(c)
    ok = caption_inside_safe_zone(c, z)
    return VerifyCheck(
        id="captions.safe_zone",
        label="third-party",
        blocking=True,
        status="pass" if ok else "fail",
        detail=f"band y {top}-{bottom}, x {c.margin_x}-{1080 - c.margin_x}; zone "
        f"y {z.top}-{z.bottom}, x {z.left}-{z.right}",
    )


def check_hook(
    ctx: StageContext,
    script: Script,
    sheet: BeatSheet,
    shots: list[Shot],
    timings: list[WordTiming],
) -> VerifyCheck:
    window = ctx.settings.verify.hook_window_s
    hook_beats = {b.id for b in sheet.beats if b.function == "hook"}
    hook_lines = {ln.id for ln in script.lines if ln.beat_id in hook_beats} or {script.lines[0].id}
    first = [t for t in timings if t.line_id in hook_lines]
    start = first[0].start_s if first else None
    visual = (
        bool(shots)
        and shots[0].start_s == 0
        and any(set(sh.line_ids) & hook_lines for sh in shots if sh.start_s < window)
    )
    ok = start is not None and start <= window and visual
    return VerifyCheck(
        id="hook.first_3_seconds",
        label="lore",
        blocking=False,
        status="pass" if ok else "warn",
        detail=f"hook words start at {start}s; hook visual in window: {visual}",
    )


def check_licences(ctx: StageContext, shots: list[Shot]) -> VerifyCheck:
    registry = Registry.load(ctx.settings.components_file)
    res = check_assets(
        [s.asset for s in shots if s.asset], registry, commercial=ctx.manifest.commercial
    )
    status = "fail" if res.errors else ("warn" if res.warnings else "pass")
    return VerifyCheck(
        id="licence.assets",
        label="rule",
        blocking=True,
        status=status,
        detail="; ".join(res.errors + res.warnings) or "all assets allowed",
    )


def check_similarity(ctx: StageContext, script: Script) -> VerifyCheck:
    n = ctx.settings.verify.similarity_window
    root = ctx.settings.runs_dir
    previous = []
    for m in ctx.history()[:n]:
        for stage in ("critique", "script"):
            p = root / m.run_id / STAGE_DIRS[stage] / "script.json"
            if p.exists():
                previous.append((m.run_id, Script.model_validate_json(p.read_text("utf-8"))))
                break
    if not previous:
        return VerifyCheck(
            id="similarity.recent",
            label="proposed",
            blocking=False,
            status="skipped",
            detail="no earlier scripts",
        )
    emb = HashingEmbedder()
    vecs = emb.embed([script.narration] + [s.narration for _, s in previous])
    sims = [(cosine(vecs[0], v), rid) for v, (rid, _) in zip(vecs[1:], previous, strict=True)]
    top, rid = max(sims)
    limit = ctx.settings.verify.similarity_max
    return VerifyCheck(
        id="similarity.recent",
        label="proposed",
        blocking=False,
        status="warn" if top > limit else "pass",
        detail=f"max cosine {top:.2f} with {rid} ({emb.name}, limit {limit})",
    )


def check_cuts(script: Script, sheet: BeatSheet, shots: list[Shot]) -> VerifyCheck:
    beat_of = {ln.id: ln.beat_id for ln in script.lines}
    within = [
        b.id
        for a, b in itertools.pairwise(shots)
        if beat_of[a.line_ids[-1]] == beat_of[b.line_ids[0]]
    ]
    boundaries = len(sheet.beats) - 1
    return VerifyCheck(
        id="cut.at_action_change",
        label="proposed",
        blocking=False,
        status="pass",
        detail=f"{len(shots) - 1 - len(within)} cut(s) at beat boundaries "
        f"(of {boundaries}); {len(within)} continuity cut(s) inside beats",
    )


def check_agent_routes(shots: list[Shot]) -> list[VerifyCheck]:
    out = []
    if not any(s.kind == "collage" for s in shots):
        out.append(
            VerifyCheck(
                id="collage.qa",
                label="fact",
                blocking=False,
                status="skipped",
                detail="no gbro collage shots",
            )
        )
    if not any(s.generator == "onetake" for s in shots):
        out.append(
            VerifyCheck(
                id="onetake.continuity",
                label="non-commercial tool",
                blocking=False,
                status="skipped",
                detail="no onetake shots",
            )
        )
    return out


def run(ctx: StageContext) -> None:
    _need("ffprobe")
    _need("ffmpeg")
    script = Script.model_validate_json(ctx.script_path().read_text("utf-8"))
    sheet = ctx.load("script", "beats.json", BeatSheet)
    shots = ctx.load_list("visuals", "shots.json", Shot)
    timings = ctx.load_list("voice", "timings.json", WordTiming)

    checks = [
        check_sources(ctx, shots),
        check_voice_format(ctx),
        check_loudness(ctx),
        check_contiguity(ctx, shots, timings),
        check_captions(ctx),
        check_hook(ctx, script, sheet, shots, timings),
        check_licences(ctx, shots),
        check_similarity(ctx, script),
        check_cuts(script, sheet, shots),
        *check_agent_routes(shots),
    ]
    failed = [c.id for c in checks if c.blocking and c.status == "fail"]
    report = VerifyReport(checks=checks, passed=not failed)
    path = ctx.write("report.json", report)
    for c in checks:
        if c.status == "warn" or (c.status == "fail" and not c.blocking):
            ctx.warn(f"verify {c.id} [{c.label}]: {c.detail}")
    if failed:
        kept = ctx.final_rel(path.name).replace("/", ".failed/", 1)  # the orchestrator keeps it
        raise StageFailedError("verify", f"blocking checks failed: {failed}; see {kept}")

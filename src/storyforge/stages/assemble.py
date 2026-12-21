"""Stage 7: assemble. Encode scenes, join, caption, mix and write ``final.mp4``.

Every scene is encoded video-only to one identical intermediate format, so the concat demuxer
can join them with stream copy. Scene lengths are quantised to whole frames from the shot
boundaries, so the joined video never drifts from the narration. ffmpeg failures are not
retried; the stderr log path goes into the manifest error (spec 7, stage 7).
"""

from __future__ import annotations

import hashlib
import itertools
import shutil
from pathlib import Path

import yaml

from storyforge.media import ffmpeg as ff
from storyforge.media.ass import build_ass, build_srt
from storyforge.media.ffprobe import check_clip, info
from storyforge.media.loudness import parse_ebur128_summary, parse_loudnorm_json
from storyforge.models.common import Script, Shot, WordTiming
from storyforge.pipeline.context import StageContext, StageFailedError
from storyforge.tts.audio import wav_duration

AUDIO_EXTS = {".mp3", ".wav", ".flac", ".m4a", ".ogg"}


def frames(shots: list[Shot], fps: int) -> list[int]:
    """Whole-frame scene lengths whose sum is the rounded timeline length."""
    edges = [round(s.start_s * fps) for s in shots] + [round(shots[-1].end_s * fps)]
    return [max(1, b - a) for a, b in itertools.pairwise(edges)]


def scene_cmd(ctx: StageContext, shot: Shot, out: str, duration: float) -> list[str]:
    v = ctx.settings.video
    src = (ctx.run.root / shot.asset.path).as_posix() if shot.asset else None
    if shot.kind in ("stock_video", "gameplay", "collage", "agent_render") and src:
        return ff.cover_fit_scene(src, out, start=shot.source_in_s, duration=duration, v=v)
    if shot.kind == "stock_image" and src:
        return ff.zoom_still_scene(src, out, duration=duration, v=v)
    if shot.kind == "test":
        return ff.testsrc_scene(out, duration=duration, v=v)
    colors = ctx.settings.visuals.title_card_colors
    return ff.title_card_scene(
        out,
        duration=duration,
        color_a=shot.params.get("color_a", colors[0]),
        color_b=shot.params.get("color_b", colors[-1]),
        v=v,
    )


def pick_music(ctx: StageContext) -> tuple[Path, dict[str, str]] | None:
    d = ctx.settings.audio.music_dir
    if d is None or not d.is_dir():
        return None
    tracks = sorted(p for p in d.iterdir() if p.suffix.lower() in AUDIO_EXTS)
    usable = [p for p in tracks if p.with_suffix(".licence.yaml").exists()]
    if len(usable) < len(tracks):
        ctx.warn(f"{len(tracks) - len(usable)} music track(s) skipped: no .licence.yaml sidecar")
    if not usable:
        return None
    seed = int(hashlib.sha256(ctx.manifest.run_id.encode()).hexdigest(), 16)
    track = usable[seed % len(usable)].resolve()  # ffmpeg runs from the stage folder
    meta = yaml.safe_load(track.with_suffix(".licence.yaml").read_text("utf-8")) or {}
    if ctx.manifest.commercial and not meta.get("commercial_use", False):
        ctx.warn(f"music {track.name} is not cleared for commercial use; no music used")
        return None
    return track, {k: str(v) for k, v in meta.items()}


def mix_audio(ctx: StageContext, voice: Path) -> tuple[str, str]:
    """Return (audio file for the final pass, description). Voice alone is already normalised."""
    music = pick_music(ctx)
    if music is None:
        return voice.as_posix(), "voice only"
    track, meta = music
    a = ctx.settings.audio
    ctx.tool(
        ff.duck_mix(
            voice.as_posix(), track.as_posix(), "mix.raw.wav", music_gain_db=a.music_gain_db
        ),
        label="duck",
    )
    res1 = ctx.tool(ff.loudnorm_measure("mix.raw.wav", a), label="loudnorm1")
    measured = parse_loudnorm_json(res1.log_path.read_text("utf-8", errors="replace"))
    ctx.tool(ff.loudnorm_apply("mix.raw.wav", "mix.wav", measured, a), label="loudnorm2")
    ctx.out("mix.raw.wav").unlink()
    ctx.decide(
        "assemble.music",
        track.name,
        f"licence {meta.get('licence', '?')}; ducked {a.music_gain_db} dB under the voice",
        decided_by="rule",
    )
    return "mix.wav", f"voice + {track.name}"


def run(ctx: StageContext) -> None:
    s = ctx.settings
    for exe in ("ffmpeg", "ffprobe"):
        if shutil.which(exe) is None:
            from storyforge.proc.run import ToolMissingError  # noqa: PLC0415

            raise ToolMissingError(f"{exe} is not on PATH")
    v = s.video
    script = Script.model_validate_json(ctx.script_path().read_text("utf-8"))
    shots = ctx.load_list("visuals", "shots.json", Shot)
    timings = ctx.load_list("voice", "timings.json", WordTiming)
    voice = ctx.input("voice", "voice.wav")
    narration_s = wav_duration(voice)

    # 1. scenes, video only, one intermediate format
    names = []
    for shot, n in zip(shots, frames(shots, v.fps), strict=True):
        name = f"scenes/{shot.id}.mp4"
        ctx.out(name)
        ctx.tool(scene_cmd(ctx, shot, name, n / v.fps), label=f"scene-{shot.id}")
        names.append(name)

    # 2. join with stream copy
    ctx.out("concat.txt").write_text(ff.concat_list(names), encoding="utf-8")
    ctx.tool(ff.concat("concat.txt", "video.mp4"), label="concat")

    # 3. captions: burned ASS in the configured mode, full SRT for accessibility
    ctx.out("subtitles.ass").write_text(build_ass(timings, script, s.captions), encoding="utf-8")
    ctx.out("subtitles.srt").write_text(build_srt(timings, script), encoding="utf-8")
    font = s.captions.font_file
    if not font.exists():
        raise StageFailedError("assemble", f"caption font {font} is missing")
    shutil.copyfile(font, ctx.out(f"fonts/{font.name}"))

    # 4. audio, then 5. one final pass: burn captions, mux audio
    audio, audio_desc = mix_audio(ctx, voice)
    ctx.tool(
        ff.final_pass("video.mp4", audio, "subtitles.ass", "fonts", "final.mp4", v), label="final"
    )

    # post-conditions
    final = ctx.out("final.mp4")
    mi = info(ctx.probe(final))
    problems = check_clip(
        mi,
        width=v.width,
        height=v.height,
        fps=v.fps,
        vcodec="h264",
        pix_fmt="yuv420p",
        acodec="aac",
        audio_streams=1,
        duration=narration_s,
        tol=v.duration_tolerance_s,
    )
    if mi.duration > v.max_duration_s:
        problems.append(f"{mi.duration:.1f}s is over the {v.max_duration_s}s platform maximum")
    res = ctx.tool(ff.ebur128("final.mp4"), label="ebur128")
    lufs = parse_ebur128_summary(res.log_path.read_text("utf-8", errors="replace")).integrated_lufs
    if abs(lufs - s.audio.target_lufs) > s.audio.tolerance_lu:
        problems.append(f"integrated loudness {lufs:.1f} LUFS, target {s.audio.target_lufs}")

    ctx.write_obj("cmd.json", [{"argv": t.argv, "log": t.log_path} for t in ctx.tool_runs])
    for tmp in ("video.mp4", "concat.txt", "mix.wav"):
        ctx.out(tmp).unlink(missing_ok=True)
    shutil.rmtree(ctx.out_dir / "scenes", ignore_errors=True)
    shutil.rmtree(ctx.out_dir / "fonts", ignore_errors=True)
    if problems:
        raise StageFailedError(
            "assemble", "final.mp4 post-condition failed: " + "; ".join(problems)
        )
    ctx.extra["output_duration_s"] = round(mi.duration, 3)
    ctx.decide(
        "assemble.output",
        f"{mi.duration:.2f}s {mi.width}x{mi.height}",
        f"{len(shots)} scene(s); captions {s.captions.mode}; {audio_desc}; {lufs:.1f} LUFS",
        decided_by="rule",
        principle_refs=["mm.signal_sparse"],
    )

"""Stage 4: voice. Synthesise each line, keep word times valid, normalise once.

Order (spec section 7, stage 4): synthesise per line; trim leading and trailing silence and
subtract the samples removed from the front from every word time; concatenate with silences
of known length while adding the running offset; run two-pass linear loudnorm on the whole
narration (a constant gain, so times do not move); write and validate ``timings.json``.
"""

from __future__ import annotations

import json
import shutil
from array import array
from pathlib import Path

import platformdirs

from storyforge.media import ffmpeg as ff
from storyforge.media.loudness import parse_loudnorm_json
from storyforge.models.common import Brief, Script, ScriptLine, WordTiming
from storyforge.pipeline.context import StageContext, StageFailedError
from storyforge.pipeline.hashing import canonical_json, sha256_bytes
from storyforge.principles.text import words as split_words
from storyforge.proc.atomic import atomic_write_text
from storyforge.tts.align import proportional, reconcile, whisper_words
from storyforge.tts.audio import read_wav, resample_linear, silence, trim_silence, write_wav
from storyforge.tts.base import LineAudio, SpokenWord, TTSEngine

LINE_SR = 24000


def cas_root(ctx: StageContext) -> Path:
    base = ctx.settings.cas_dir or Path(platformdirs.user_cache_dir("storyforge"))
    return base / "tts"


def line_key(tts: TTSEngine, line: ScriptLine, lang: str) -> str:
    return sha256_bytes(
        canonical_json(
            {
                "text": line.text,
                "voice": line.voice,
                "speed": line.speed,
                "engine": tts.name,
                "version": tts.version,
                "lang": lang,
            }
        )
    )


def _synth_cached(ctx: StageContext, line: ScriptLine, *, fresh: bool = False) -> LineAudio:
    tts = ctx.tts
    key = line_key(tts, line, ctx.settings.tts.lang_code)
    root = cas_root(ctx)
    wav, meta = root / f"{key}.wav", root / f"{key}.json"
    if not fresh and wav.exists() and meta.exists():
        samples, sr = read_wav(wav)
        data = json.loads(meta.read_text("utf-8"))
        words = (
            [SpokenWord(w[0], w[1], w[2]) for w in data["words"]]
            if data.get("words") is not None
            else None
        )
        ctx.log.info("voice.cache.hit", line_id=line.id)
        return LineAudio(samples, sr, words, {"cache": "hit"})
    audio = tts.synth(line.text, voice=line.voice, speed=line.speed)
    if audio.sample_rate != LINE_SR:  # word times are in seconds, so they are unchanged
        audio = LineAudio(
            resample_linear(audio.samples, audio.sample_rate, LINE_SR),
            LINE_SR,
            audio.words,
            audio.meta,
        )
    root.mkdir(parents=True, exist_ok=True)
    write_wav(wav, audio.samples, audio.sample_rate)
    stored = [[w.text, w.start_s, w.end_s] for w in audio.words] if audio.words else None
    atomic_write_text(meta, json.dumps({"words": stored}))
    return audio


def _time_line(
    ctx: StageContext, line: ScriptLine, audio: LineAudio, trimmed_path: Path
) -> tuple[list[SpokenWord], float, str]:
    """Timed display words for one trimmed line, the match ratio and the method used."""
    display = split_words(line.text)
    dur = audio.duration_s
    if audio.words is not None:
        timed, ratio = reconcile(display, audio.words, dur)
        return timed, ratio, "native"
    aligner = ctx.settings.tts.aligner
    if aligner == "faster-whisper":
        timed, ratio = reconcile(display, whisper_words(str(trimmed_path)), dur)
        return timed, ratio, "faster-whisper"
    if aligner == "ctc":
        raise StageFailedError(
            "voice",
            "the ctc aligner is research-only (CC-BY-NC weights) and "
            "has no adapter yet; use faster-whisper",
        )
    ctx.warn(f"{line.id}: engine has no word timings; proportional estimate used")
    return proportional(display, dur), 1.0, "proportional"


def _one_line(
    ctx: StageContext, line: ScriptLine, *, fresh: bool
) -> tuple[LineAudio, list[SpokenWord], float, str]:
    raw = _synth_cached(ctx, line, fresh=fresh)
    trimmed, front = trim_silence(raw.samples, raw.sample_rate, ctx.settings.tts.trim_threshold_db)
    if not trimmed:
        raise StageFailedError("voice", f"{line.id}: synthesis produced only silence")
    shift = front / raw.sample_rate
    words = (
        [
            SpokenWord(w.text, max(0.0, w.start_s - shift), max(0.0, w.end_s - shift))
            for w in raw.words
        ]
        if raw.words is not None
        else None
    )
    audio = LineAudio(trimmed, raw.sample_rate, words, raw.meta)
    path = ctx.out(f"{line.id}.wav")
    write_wav(path, audio.samples, audio.sample_rate)
    timed, ratio, method = _time_line(ctx, line, audio, path)
    return audio, timed, ratio, method


def check_invariants(timings: list[WordTiming], duration_s: float) -> list[str]:
    problems = []
    prev = 0.0
    for t in timings:
        if t.start_s < prev - 1e-6:
            problems.append(f"{t.line_id}#{t.index} starts before the previous word")
        if t.end_s < t.start_s:
            problems.append(f"{t.line_id}#{t.index} ends before it starts")
        if t.end_s > duration_s + 1e-3:
            problems.append(f"{t.line_id}#{t.index} ends after the audio ({duration_s:.3f}s)")
        prev = t.start_s
    return problems


def normalise(ctx: StageContext, src: Path, out: Path) -> dict[str, str]:
    a = ctx.settings.audio
    res1 = ctx.tool(ff.loudnorm_measure(src, a), label="loudnorm1")
    measured = parse_loudnorm_json(res1.log_path.read_text("utf-8", errors="replace"))
    res2 = ctx.tool(ff.loudnorm_apply(src, out, measured, a), label="loudnorm2")
    second = parse_loudnorm_json(res2.log_path.read_text("utf-8", errors="replace"))
    if second.get("normalization_type") != "linear":
        ctx.warn(
            f"loudnorm pass 2 fell back to {second.get('normalization_type')} normalisation; "
            "word times are still valid but the gain is not constant"
        )
    return second


def run(ctx: StageContext) -> None:
    s = ctx.settings
    if shutil.which("ffmpeg") is None:
        from storyforge.proc.run import ToolMissingError  # noqa: PLC0415

        raise ToolMissingError("ffmpeg is not on PATH")
    script = Script.model_validate_json(ctx.script_path().read_text("utf-8"))
    brief = ctx.load("prepare", "brief.json", Brief)
    within = s.tts.pause_within_beat_ms / 1000
    section = s.tts.pause_section_ms / 1000

    full: array[int] = array("h")
    timings: list[WordTiming] = []
    methods: dict[str, int] = {}
    offset = 0.0
    prev_beat: str | None = None
    for line in script.lines:
        if prev_beat is not None:
            gap = section if line.beat_id != prev_beat else within
            full.extend(silence(gap, LINE_SR))
            offset = len(full) / LINE_SR
        audio, timed, ratio, method = _one_line(ctx, line, fresh=False)
        if ratio < s.tts.min_match_ratio:
            ctx.warn(f"{line.id}: alignment match ratio {ratio:.2f}; re-synthesising once")
            audio, timed, ratio, method = _one_line(ctx, line, fresh=True)
            if ratio < s.tts.min_match_ratio:
                raise StageFailedError(
                    "voice",
                    f"{line.id}: alignment match ratio {ratio:.2f} below {s.tts.min_match_ratio}",
                )
        methods[method] = methods.get(method, 0) + 1
        ctx.log.info(
            "voice.line.finished",
            line_id=line.id,
            duration_s=round(audio.duration_s, 3),
            match_ratio=round(ratio, 3),
            method=method,
        )
        for i, w in enumerate(timed):
            timings.append(
                WordTiming(
                    line_id=line.id,
                    index=i,
                    word=w.text,
                    start_s=round(offset + w.start_s, 4),
                    end_s=round(offset + w.end_s, 4),
                )
            )
        full.extend(audio.samples)
        offset = len(full) / LINE_SR
        prev_beat = line.beat_id

    total = len(full) / LINE_SR
    problems = check_invariants(timings, total)
    if problems:
        raise StageFailedError("voice", "timing invariants failed: " + "; ".join(problems[:5]))

    raw = ctx.out("narration.raw.wav")
    write_wav(raw, full, LINE_SR)
    second = normalise(ctx, raw, ctx.out("voice.wav"))
    raw.unlink()
    ctx.write_list("timings.json", timings)

    target = brief.target_duration_s
    tol = s.script.duration_tolerance
    if abs(total - target) > tol * target:
        ctx.warn(f"narration is {total:.1f}s against a {target:.0f}s target (tolerance ±{tol:.0%})")
    ctx.decide(
        "voice.engine",
        f"{ctx.tts.name} {ctx.tts.version}",
        f"timings: {', '.join(f'{k} x{v}' for k, v in sorted(methods.items()))}; "
        f"loudnorm {second.get('normalization_type')}, "
        f"output {second.get('output_i')} LUFS",
        decided_by="config",
    )

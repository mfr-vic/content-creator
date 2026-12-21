"""Pure ffmpeg command builders (spec section 10). Each returns ``list[str]`` and never
touches the filesystem, so it can be golden-tested. Paths are passed as given, usually
relative to the stage directory the command runs in.

One master format: 1080x1920, 30 fps, H.264 High, yuv420p, CRF 18 capped at 12 Mbps,
closed GOP of half the frame rate, AAC 48 kHz stereo 192 kbps, fast start.
"""

from __future__ import annotations

from pathlib import Path

from storyforge.settings import AudioSettings, VideoSettings

BASE = ["ffmpeg", "-hide_banner", "-nostdin", "-y", "-loglevel", "error"]


def _p(path: Path | str) -> str:
    return path.as_posix() if isinstance(path, Path) else path


def _fmt(x: float) -> str:
    return f"{x:.3f}".rstrip("0").rstrip(".") or "0"


def enc_v(v: VideoSettings) -> list[str]:
    gop = str(max(1, v.fps // 2))
    return [
        "-c:v",
        "libx264",
        "-profile:v",
        "high",
        "-level:v",
        "4.2",
        "-preset",
        v.preset,
        "-crf",
        str(v.crf),
        "-maxrate",
        v.maxrate,
        "-bufsize",
        v.bufsize,
        "-pix_fmt",
        "yuv420p",
        "-r",
        str(v.fps),
        "-g",
        gop,
        "-keyint_min",
        gop,
        "-sc_threshold",
        "0",
        "-bf",
        "2",
        "-flags",
        "+cgop",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-color_range",
        "tv",
        "-video_track_timescale",
        "15360",
    ]


def enc_a() -> list[str]:
    return ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]


def _tail(v: VideoSettings) -> str:
    return f"setsar=1,fps={v.fps},format=yuv420p"


def cover_fit_scene(
    src: Path | str, out: Path | str, *, start: float, duration: float, v: VideoSettings
) -> list[str]:
    """Scale up and centre-crop a clip; trim is frame-accurate because it re-encodes."""
    vf = (
        f"scale={v.width}:{v.height}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={v.width}:{v.height},{_tail(v)}"
    )
    return [
        *BASE,
        "-ss",
        _fmt(start),
        "-t",
        _fmt(duration),
        "-i",
        _p(src),
        "-an",
        "-vf",
        vf,
        *enc_v(v),
        "-t",
        _fmt(duration),
        _p(out),
    ]


def blur_fit_scene(
    src: Path | str, out: Path | str, *, start: float, duration: float, v: VideoSettings
) -> list[str]:
    """Keep a whole landscape frame over a blurred, darkened copy of itself."""
    fc = (
        "[0:v]split=2[bg][fg];"
        f"[bg]scale={v.width}:{v.height}:force_original_aspect_ratio=increase,"
        f"crop={v.width}:{v.height},gblur=sigma=30,eq=brightness=-0.08[bgb];"
        f"[fg]scale={v.width}:{v.height}:force_original_aspect_ratio=decrease:flags=lanczos[fgs];"
        f"[bgb][fgs]overlay=(W-w)/2:(H-h)/2,{_tail(v)}[v]"
    )
    return [
        *BASE,
        "-ss",
        _fmt(start),
        "-t",
        _fmt(duration),
        "-i",
        _p(src),
        "-an",
        "-filter_complex",
        fc,
        "-map",
        "[v]",
        *enc_v(v),
        "-t",
        _fmt(duration),
        _p(out),
    ]


def zoom_still_scene(
    src: Path | str, out: Path | str, *, duration: float, v: VideoSettings
) -> list[str]:
    """Still photo with a slow zoom, so no shot is static."""
    frames = max(1, round(duration * v.fps))
    w2, h2 = v.width * 2, v.height * 2
    vf = (
        f"scale={w2}:{h2}:force_original_aspect_ratio=increase,crop={w2}:{h2},"
        f"zoompan=z='min(zoom+0.0008,1.12)':d={frames}:x='iw/2-(iw/zoom/2)':"
        f"y='ih/2-(ih/zoom/2)':s={v.width}x{v.height}:fps={v.fps},setsar=1,format=yuv420p"
    )
    return [
        *BASE,
        "-loop",
        "1",
        "-framerate",
        str(v.fps),
        "-t",
        _fmt(duration),
        "-i",
        _p(src),
        "-an",
        "-vf",
        vf,
        *enc_v(v),
        "-t",
        _fmt(duration),
        _p(out),
    ]


def title_card_scene(
    out: Path | str, *, duration: float, color_a: str, color_b: str, v: VideoSettings
) -> list[str]:
    """A slowly moving two-colour gradient: the fallback route still moves."""
    src = (
        f"gradients=s={v.width}x{v.height}:c0={color_a}:c1={color_b}:"
        f"speed=0.008:r={v.fps}:d={_fmt(duration)}"
    )
    return [
        *BASE,
        "-f",
        "lavfi",
        "-i",
        src,
        "-an",
        "-vf",
        _tail(v),
        *enc_v(v),
        "-t",
        _fmt(duration),
        _p(out),
    ]


def testsrc_scene(out: Path | str, *, duration: float, v: VideoSettings) -> list[str]:
    src = f"testsrc2=size={v.width}x{v.height}:rate={v.fps}:duration={_fmt(duration)}"
    return [*BASE, "-f", "lavfi", "-i", src, "-an", "-vf", _tail(v), *enc_v(v), _p(out)]


def concat(list_file: Path | str, out: Path | str) -> list[str]:
    """Stream-copy join; only valid because every scene shares ``enc_v``."""
    return [*BASE, "-f", "concat", "-safe", "0", "-i", _p(list_file), "-c", "copy", _p(out)]


def concat_list(names: list[str]) -> str:
    return "".join(f"file '{n}'\n" for n in names)


def _loudnorm(a: AudioSettings) -> str:
    return f"loudnorm=I={_fmt(a.target_lufs)}:TP={_fmt(a.true_peak_db)}:LRA={_fmt(a.lra)}"


def loudnorm_measure(src: Path | str, a: AudioSettings) -> list[str]:
    """Pass 1: measure. The JSON summary is printed at info level on stderr."""
    return [
        "ffmpeg",
        "-hide_banner",
        "-nostdin",
        "-nostats",
        "-loglevel",
        "info",
        "-i",
        _p(src),
        "-af",
        f"{_loudnorm(a)}:print_format=json",
        "-f",
        "null",
        "-",
    ]


def loudnorm_apply(
    src: Path | str, out: Path | str, measured: dict[str, str], a: AudioSettings
) -> list[str]:
    """Pass 2: linear gain to the target, resampled to 48 kHz (loudnorm oversamples)."""
    af = (
        f"{_loudnorm(a)}:measured_I={measured['input_i']}:measured_TP={measured['input_tp']}"
        f":measured_LRA={measured['input_lra']}:measured_thresh={measured['input_thresh']}"
        f":offset={measured['target_offset']}:linear=true:print_format=json"
    )
    return [
        "ffmpeg",
        "-hide_banner",
        "-nostdin",
        "-nostats",
        "-loglevel",
        "info",
        "-y",
        "-i",
        _p(src),
        "-af",
        af,
        "-ar",
        "48000",
        "-ac",
        "2",
        "-c:a",
        "pcm_s16le",
        _p(out),
    ]


def duck_mix(
    voice: Path | str, music: Path | str, out: Path | str, *, music_gain_db: float
) -> list[str]:
    """Music ducked under the voice; music is the first sidechaincompress input."""
    gain = 10 ** (music_gain_db / 20)
    fc = (
        "[0:a]aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[vo][sc];"
        f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={gain:.4f}[mu];"
        "[mu][sc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400:knee=4[duck];"
        "[vo][duck]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[a]"
    )
    return [
        *BASE,
        "-i",
        _p(voice),
        "-stream_loop",
        "-1",
        "-i",
        _p(music),
        "-filter_complex",
        fc,
        "-map",
        "[a]",
        "-ar",
        "48000",
        "-c:a",
        "pcm_s16le",
        _p(out),
    ]


def final_pass(
    video: Path | str,
    audio: Path | str,
    subs: Path | str,
    fonts_dir: Path | str,
    out: Path | str,
    v: VideoSettings,
) -> list[str]:
    """Burn captions with libass and mux the single continuous audio track."""
    vf = f"ass={_p(subs)}:fontsdir={_p(fonts_dir)}"
    return [
        *BASE,
        "-i",
        _p(video),
        "-i",
        _p(audio),
        "-vf",
        vf,
        "-map",
        "0:v",
        "-map",
        "1:a",
        *enc_v(v),
        *enc_a(),
        "-shortest",
        "-movflags",
        "+faststart",
        _p(out),
    ]


def ebur128(src: Path | str) -> list[str]:
    return [
        "ffmpeg",
        "-hide_banner",
        "-nostdin",
        "-nostats",
        "-loglevel",
        "info",
        "-i",
        _p(src),
        "-af",
        "ebur128=peak=true",
        "-f",
        "null",
        "-",
    ]


def last_frame(src: Path | str, out: Path | str) -> list[str]:
    return [*BASE, "-sseof", "-0.1", "-i", _p(src), "-frames:v", "1", "-update", "1", _p(out)]


def safe_zone_overlay(
    video: Path | str, out: Path | str, box: tuple[int, int, int, int], v: VideoSettings
) -> list[str]:
    """Debug render for the approver: the caption/subject safe zone drawn as a box."""
    left, top, right, bottom = box
    sx, sy = v.width / 1080, v.height / 1920
    vf = (
        f"drawbox=x={int(left * sx)}:y={int(top * sy)}:w={int((right - left) * sx)}:"
        f"h={int((bottom - top) * sy)}:color=lime@0.8:t=4"
    )
    return [*BASE, "-i", _p(video), "-vf", vf, "-c:a", "copy", *enc_v(v), _p(out)]

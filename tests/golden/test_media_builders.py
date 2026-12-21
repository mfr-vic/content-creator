"""Golden tests: ffmpeg argv lists and subtitle text compared with reviewed snapshots."""

from __future__ import annotations

from pathlib import Path

from syrupy.assertion import SnapshotAssertion

from storyforge.media import ffmpeg as ff
from storyforge.media.ass import build_ass, build_srt, caption_inside_safe_zone
from storyforge.models.common import Script, ScriptLine, WordTiming
from storyforge.settings import AudioSettings, CaptionSettings, SafeZone, VideoSettings

V = VideoSettings()
A = AudioSettings()


def test_scene_builders(snapshot: SnapshotAssertion) -> None:
    cmds = {
        "cover": ff.cover_fit_scene(
            Path("in.mp4"), "scenes/S001.mp4", start=2.0, duration=3.5, v=V
        ),
        "blur": ff.blur_fit_scene("in.mp4", "scenes/S002.mp4", start=0, duration=2, v=V),
        "zoom": ff.zoom_still_scene("p.jpg", "scenes/S003.mp4", duration=4, v=V),
        "title": ff.title_card_scene(
            "scenes/S004.mp4", duration=1.5, color_a="0x1d3557", color_b="0xe63946", v=V
        ),
        "test": ff.testsrc_scene("scenes/S005.mp4", duration=1, v=V),
    }
    assert cmds == snapshot


def test_audio_and_final_builders(snapshot: SnapshotAssertion) -> None:
    measured = {
        "input_i": "-23.1",
        "input_tp": "-4.0",
        "input_lra": "3.2",
        "input_thresh": "-33.4",
        "target_offset": "0.1",
    }
    cmds = {
        "measure": ff.loudnorm_measure("raw.wav", A),
        "apply": ff.loudnorm_apply("raw.wav", "voice.wav", measured, A),
        "duck": ff.duck_mix("voice.wav", "music.mp3", "mix.wav", music_gain_db=-15),
        "concat": ff.concat("concat.txt", "video.mp4"),
        "final": ff.final_pass("video.mp4", "voice.wav", "subtitles.ass", "fonts", "final.mp4", V),
        "ebur128": ff.ebur128("final.mp4"),
    }
    assert cmds == snapshot
    assert ff.concat_list(["scenes/S001.mp4"]) == "file 'scenes/S001.mp4'\n"


def _timed() -> tuple[list[WordTiming], Script]:
    script = Script(
        title="t",
        lines=[
            ScriptLine(id="L001", beat_id="B1", text="You get 1 clue.", on_screen_text="1 clue"),
            ScriptLine(id="L002", beat_id="B2", text="Look closer now."),
        ],
    )
    words, t = [], 0.0
    for line in script.lines:
        for i, w in enumerate(line.text.split()):
            words.append(
                WordTiming(
                    line_id=line.id, index=i, word=w, start_s=round(t, 3), end_s=round(t + 0.25, 3)
                )
            )
            t += 0.3
        t += 0.4
    return words, script


def test_ass_engage_and_signal(snapshot: SnapshotAssertion) -> None:
    words, script = _timed()
    engage = build_ass(words, script, CaptionSettings())
    signal = build_ass(words, script, CaptionSettings(mode="signal"))
    assert {"engage": engage, "signal": signal, "srt": build_srt(words, script)} == snapshot
    assert "1 CLUE" in signal and "LOOK" not in signal


def test_default_caption_band_is_inside_safe_zone() -> None:
    assert caption_inside_safe_zone(CaptionSettings(), SafeZone())
    assert not caption_inside_safe_zone(CaptionSettings(y=1700), SafeZone())

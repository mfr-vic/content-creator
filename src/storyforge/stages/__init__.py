"""The nine stages in order, with everything that goes into each stage's cache key.

Bump a stage's ``version`` by hand when a code change alters its output; that invalidates
the cache for that stage and everything after it.
"""

from __future__ import annotations

from pathlib import Path

from storyforge.pipeline.context import StageSpec
from storyforge.principles.library import principle_files
from storyforge.settings import Settings
from storyforge.stages import (
    assemble,
    critique,
    ideate,
    prepare,
    publish,
    script,
    verify,
    visuals,
    voice,
)


def _principles(s: Settings) -> dict[str, Path]:
    return principle_files(s.principles_dir)


def _registry(s: Settings) -> dict[str, Path]:
    return {"config/components.yaml": s.components_file}


def _principles_and_registry(s: Settings) -> dict[str, Path]:
    return _principles(s) | _registry(s)


def _fonts(s: Settings) -> dict[str, Path]:
    return {"caption_font": s.captions.font_file}


LLM_KEYS = ("llm.provider", "llm.max_tokens", "llm.refusal_fallback")

STAGES: list[StageSpec] = [
    StageSpec(
        name="prepare",
        version=1,
        fn=prepare.run,
        config_keys=(
            *LLM_KEYS,
            "llm.ideate_effort",
            "script.default_audience",
            "script.default_platform",
            "script.default_duration_s",
            "video.max_duration_s",
        ),
        prompts=("prepare/brief",),
        model_keys=("llm.ideate_model",),
        root_inputs=("input.json", "inputs"),
    ),
    StageSpec(
        name="ideate",
        version=1,
        fn=ideate.run,
        depends_on=("prepare",),
        config_keys=(
            *LLM_KEYS,
            "llm.ideate_effort",
            "ideate",
            "variation",
            "script.words_per_minute",
        ),
        prompts=("ideate/directions", "ideate/generate", "ideate/default_idea", "ideate/judge"),
        model_keys=("llm.ideate_model",),
        repo_inputs=_principles,
        run_inputs=(("prepare", "brief.json"),),
    ),
    StageSpec(
        name="script",
        version=1,
        fn=script.run,
        depends_on=("prepare", "ideate"),
        config_keys=(*LLM_KEYS, "llm.script_effort", "script", "tts.voice", "tts.speed"),
        prompts=("script/draft",),
        model_keys=("llm.script_model",),
        repo_inputs=_principles,
        run_inputs=(("prepare", "brief.json"), ("ideate", "chosen.json")),
    ),
    StageSpec(
        name="critique",
        version=1,
        fn=critique.run,
        depends_on=("prepare", "ideate", "script"),
        config_keys=(
            *LLM_KEYS,
            "llm.critique_effort",
            "llm.script_effort",
            "critique",
            "script",
            "verify.hook_window_s",
            "tts.voice",
            "tts.speed",
        ),
        prompts=(
            "critique/hook_judge",
            "critique/payoff_nli",
            "critique/deletion_test",
            "critique/belief_trace",
            "critique/beat_valence",
            "critique/tension_judge",
            "critique/revise",
            "script/draft",
        ),
        model_keys=("llm.critique_model", "llm.script_model"),
        repo_inputs=_principles,
        run_inputs=(
            ("prepare", "brief.json"),
            ("ideate", "chosen.json"),
            ("script", "beats.json"),
            ("script", "script.json"),
        ),
    ),
    StageSpec(
        name="voice",
        version=1,
        fn=voice.run,
        depends_on=("prepare", "critique"),
        config_keys=("tts", "audio", "script.duration_tolerance"),
        tools=("ffmpeg",),
        run_inputs=(("critique", "script.json"), ("prepare", "brief.json")),
    ),
    StageSpec(
        name="visuals",
        version=1,
        fn=visuals.run,
        depends_on=("critique", "voice"),
        config_keys=("visuals", "video.fps"),
        tools=("ffprobe",),
        repo_inputs=_registry,
        run_inputs=(("critique", "script.json"), ("voice", "timings.json"), ("voice", "voice.wav")),
    ),
    StageSpec(
        name="verify",
        version=1,
        fn=verify.run,
        depends_on=("script", "critique", "voice", "visuals"),
        config_keys=("verify", "audio", "captions", "safe_zone"),
        tools=("ffmpeg", "ffprobe"),
        repo_inputs=_registry,
        run_inputs=(
            ("critique", "script.json"),
            ("script", "beats.json"),
            ("voice", "timings.json"),
            ("voice", "voice.wav"),
            ("visuals", "shots.json"),
        ),
    ),
    StageSpec(
        name="assemble",
        version=1,
        fn=assemble.run,
        depends_on=("critique", "voice", "visuals", "verify"),
        config_keys=("video", "audio", "captions", "visuals.title_card_colors"),
        tools=("ffmpeg", "ffprobe"),
        repo_inputs=_fonts,
        run_inputs=(
            ("critique", "script.json"),
            ("voice", "timings.json"),
            ("voice", "voice.wav"),
            ("visuals", "shots.json"),
        ),
    ),
    StageSpec(
        name="publish",
        version=1,
        fn=publish.run,
        depends_on=("prepare", "ideate", "critique", "visuals", "assemble"),
        config_keys=("publish", "tts"),
        repo_inputs=_principles_and_registry,
        run_inputs=(("assemble", "final.mp4"), ("visuals", "credits.json")),
    ),
]

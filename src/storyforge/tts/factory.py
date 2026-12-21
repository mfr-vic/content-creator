"""Choose the TTS engine from settings."""

from __future__ import annotations

from typing import TYPE_CHECKING

from storyforge.tts.base import TTSEngine

if TYPE_CHECKING:
    from storyforge.pipeline.context import StageContext


def make_tts(ctx: StageContext) -> TTSEngine:
    s = ctx.settings
    if s.tts.engine == "fake":
        from storyforge.tts.fake import FakeTTS  # noqa: PLC0415

        return FakeTTS()
    if s.tts.engine == "voicestudio":
        from storyforge.tts.voicestudio_engine import VoiceStudioEngine  # noqa: PLC0415

        key = s.omnivoice_api_key.get_secret_value() if s.omnivoice_api_key else None
        return VoiceStudioEngine(s.tts.voicestudio, api_key=key)
    from storyforge.tts.kokoro_engine import KokoroEngine  # noqa: PLC0415

    return KokoroEngine(lang_code=s.tts.lang_code)

"""VoiceStudio over HTTP, unmodified (spec section 9.2). Phase 10.

The app is AGPL-3.0-only: storyforge calls it over HTTP and copies none of its source. Its
default OmniVoice weights are CC-BY-NC, which the licence gate refuses in commercial mode.
VoiceStudio's synthesis routers do not check that a clone profile has a consent record, so
storyforge enforces it: a cloned voice without ``consent_ref`` is refused.
"""

from __future__ import annotations

import io
import wave

import httpx

from storyforge.settings import VoiceStudioSettings
from storyforge.tts.audio import resample_linear, to_array
from storyforge.tts.base import LineAudio, VoiceRefusedError

SR = 24000


class VoiceStudioEngine:
    name = "voicestudio"
    version = "0.6.2-beta.1"

    def __init__(
        self,
        cfg: VoiceStudioSettings,
        api_key: str | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        if cfg.clone and not cfg.consent_ref:
            raise VoiceRefusedError(
                "cloned voice refused: set tts.voicestudio.consent_ref to the recorded consent"
            )
        self.cfg = cfg
        self.component = cfg.engine_component
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self.client = client or httpx.Client(base_url=cfg.url, headers=headers, timeout=660)

    def synth(self, text: str, *, voice: str, speed: float) -> LineAudio:
        r = self.client.post(
            "/v1/audio/speech",
            json={
                "model": self.cfg.model,
                "input": text[:4096],
                "voice": self.cfg.voice or voice,
                "response_format": "wav",
                "speed": speed,
            },
        )
        r.raise_for_status()
        with wave.open(io.BytesIO(r.content), "rb") as w:
            sr, ch = w.getframerate(), w.getnchannels()
            a = to_array(w.readframes(w.getnframes()))
        if ch > 1:
            a = a[::ch]
        meta = {"voice": self.cfg.voice, "engine": self.component}
        if self.cfg.consent_ref:
            meta["consent_ref"] = self.cfg.consent_ref
        return LineAudio(resample_linear(a, sr, SR), SR, None, meta)
